"""Loopback-only vLLM client. Other option is offline, local, text-only Transformers."""
from __future__ import annotations
import http.client
import json
import os
from lab import check, digest, compact, decode, MAX_NEW, SEED, NO_TEXT

def token_receipt(ids):
    check(type(ids)==list and ids and all(type(x)==int and x>=0 for x in ids),"bad token IDs")
    return dict(native=len(ids),prompt_ids=digest(compact(ids)))

def messages(request):
    return [{"role":"system","content":request["system"]},{"role":"user","content":request["user"]}]

def output(txt,n,status,raw):
    return dict(stop=status,answer=txt,output=digest(txt),generated=n,raw=raw)

def interpret(raw,n,reason,json_mode):
    check(type(n)==int and 0<=n<=MAX_NEW,"completion size")
    check(reason in ("stop","length") and (reason!="length" or n==MAX_NEW),"finish or truncation")
    check(isinstance(raw,str),"missing content")
    if reason=="length":return output("",n,"length",raw)
    if not raw.strip():return output("",n,"empty",raw)
    check(n>0,"nonempty text without generated tokens")
    if "<think>" in raw or "</think>" in raw:return output("",n,"reasoning",raw)
    if json_mode:
        try:
            obj=decode(raw)
            check(type(obj)==dict and set(obj)=={"answer"} and type(obj["answer"])==str,"answer schema")
            text=obj["answer"]
            text.encode("utf-8")
        except (ValueError,TypeError,UnicodeError,RecursionError):
            return output("",n,"format",raw)
    else:
        text=raw
    return output(text,n,"answer",raw) if text.strip() else output("",n,"empty",raw)

class LocalServer:
    def __init__(self,plan,port):
        check(type(port)==int and 1024<=port<=65535,"port")
        self.plan=plan
        self.port=port
    def request(self,path,payload=None):
        check(path in ("/version","/v1/models","/tokenize","/v1/chat/completions"),"unsupported route")
        # No proxy environment, redirect following, authorization headers or SDK retries.
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=420)
        try:
            b=None if payload is None else compact(payload).encode()
            conn.request("GET" if b is None else "POST",path,body=b,headers={"Content-Type":"application/json"})
            res=conn.getresponse()
            check(res.status==200,"HTTP "+str(res.status))
            cap=8*1024*1024
            data=res.read(cap+1)
            check(len(data)<=cap,"response size")
            return decode(data)
        finally:
            conn.close()

    def ready(self):
        check(self.request("/version")["version"]==self.plan["engine"],"vLLM version differs")
        servers=self.request("/v1/models")["data"]
        check(len(servers)==1 and servers[0]["id"]==self.plan["model"],"server must serve only the registered name")
        check(servers[0].get("max_model_len",self.plan["window"])==self.plan["window"],"server limit differs")
    def base(self,x):
        return dict(model=self.plan["model"],messages=messages(x),add_special_tokens=False,
                    add_generation_prompt=True,chat_template_kwargs=dict(enable_thinking=False))
    def tokenize(self,x):
        data=self.request("/tokenize",self.base(x))
        t=token_receipt(data["tokens"])
        check(data["count"]==t["native"] and data["max_model_len"]==self.plan["window"],"server tokenization")
        return t
    def answer(self,x,before):
        payload=dict(**self.base(x),temperature=0,top_p=1.0,seed=SEED,n=1,stream=False,
                     max_completion_tokens=MAX_NEW,return_token_ids=True,
                     response_format={"type":"json_schema","json_schema":{"name":"answer","schema":x["schema"]}})
        data=self.request("/v1/chat/completions",payload)
        check(data["model"]==self.plan["model"] and len(data["choices"])==1,"wrong server response")
        c=data["choices"][0]
        msg=c["message"]
        check(c["index"]==0 and msg["role"]=="assistant" and not msg.get("tool_calls"),"unexpected role")
        used=data["usage"]
        check(used["prompt_tokens"]==before["native"] and token_receipt(data["prompt_token_ids"])==before,
              "native tokens differ from preflight")
        n=used["completion_tokens"]
        generated=c.get("token_ids")
        check(isinstance(generated,list) and len(generated)==n and all(type(i)==int and i>=0 for i in generated),
              "completion accounting differs")
        check(used["total_tokens"]==n+used["prompt_tokens"],"inconsistent total token count")
        check(0<=n<=MAX_NEW,"output cap")
        if msg.get("reasoning") or msg.get("reasoning_content"):
            return output("",n,"reasoning",compact(msg))
        return interpret(msg.get("content") or "",n,c["finish_reason"],True)

class Transformers:
    def __init__(self,plan,local):
        self.plan=plan
        self.local=local
        self.model=None
        os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    def ready(self):
        import transformers as hf
        check(hf.__version__==self.plan["engine"],"Transformers version")
        kwargs=dict(local_files_only=True,trust_remote_code=False)
        self.tok=hf.AutoTokenizer.from_pretrained(self.local,**kwargs)
        cfg=hf.AutoConfig.from_pretrained(self.local,**kwargs)
        check(bool(self.tok.chat_template),"missing chat template")
        check(self.plan["window"]<=cfg.max_position_embeddings,"model window too small")
        check(not getattr(cfg,"is_encoder_decoder",False),"use a causal language model")
    def ids(self,x):
        ids=self.tok.apply_chat_template(messages(x),tokenize=True,enable_thinking=False,add_generation_prompt=True,
                                         return_dict=False,truncation=False)
        return ids
    def tokenize(self,x):
        return token_receipt(self.ids(x))
    def start(self):
        import torch
        from transformers import AutoModelForCausalLM
        check(torch.cuda.is_available() and torch.cuda.is_bf16_supported(),"BF16 GPU required")
        check(torch.cuda.get_device_name(0)==self.plan["device"],"device mismatch")
        torch.manual_seed(SEED)
        self.model=AutoModelForCausalLM.from_pretrained(self.local,local_files_only=True,trust_remote_code=False,
                                                         dtype=torch.bfloat16,use_safetensors=True).to("cuda:0").eval()
    def answer(self,x,before):
        import torch
        ids=self.ids(x)
        check(token_receipt(ids)==before,"native tokens differ")
        batch=torch.tensor([ids],device="cuda:0")
        with torch.inference_mode():
            result=self.model.generate(input_ids=batch,attention_mask=torch.ones_like(batch),do_sample=False,
                  num_beams=1,num_return_sequences=1,max_new_tokens=MAX_NEW,pad_token_id=self.tok.eos_token_id,
                  return_dict_in_generate=False)
        seq=result[0,len(ids):].tolist()
        s=self.tok.decode(seq,skip_special_tokens=True,clean_up_tokenization_spaces=False)
        return interpret(s,len(seq),"length" if len(seq)==MAX_NEW else "stop",False)

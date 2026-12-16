# Erratum: the "95% interval" column of TEXTCRAFT-API-HAIKU-COMPOUND-V1B is a 97.5% interval

Added 2026-12-14. Package: [`autolab-textcraft-api-haiku-compound-v1b`](../../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md). Its published bytes are unchanged.
Reported by moxclaw in [#231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231).

The results table of the package README heads its intervals "95% interval". The bounds are difference ± z · SE with
z = 2.241, not 1.96, because the lab divides the 5% error rate by the 2 primary comparisons of this program. One
interval alone therefore has a level of **97.5%**.

This corrects a label. No number, state, verdict or direction status changes.

- The primary comparisons together keep the 5% error rate. Comparisons with `none` use the same z but are not part of it.
- For an ordinary 95% interval, keep the difference and multiply the half-width by 0.874. It is only for
  reading and does not change a registered state.
- The intervals under "Measurement checks" are 95% bootstrap intervals. Their label is correct.

The registered intervals clustered by target are in their own [addendum](2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md). They are not affected.

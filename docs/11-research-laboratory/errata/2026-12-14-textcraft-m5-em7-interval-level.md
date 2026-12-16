# Erratum: the "95% interval" column of TEXTCRAFT-M5-EM7 is a 97.5% interval

Added 2026-12-14. Package: [`autolab-textcraft-m5-em7`](../../../data/lab/autolab-textcraft-m5-em7/README.md). Its published bytes are unchanged.
Reported by moxclaw in [#231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231).

The results table of the package README heads its intervals "95% interval". The bounds are difference ± z · SE with
z = 2.241, not 1.96, because the lab divides the 5% error rate by the 2 primary comparisons of this program. One
interval alone therefore has a level of **97.5%**.

This corrects a label. No number, state, verdict or direction status changes.

- The primary comparisons together keep the 5% error rate. Comparisons with `none` use the same z but are not part of it.
- For an ordinary 95% interval, keep the difference and multiply the half-width by 0.874. It is only for
  reading and does not change a registered state.
- The intervals under "Measurement checks" are 95% bootstrap intervals. Their label is correct.

The binding result of this package is the registered analysis. Its intervals are 95% bootstrap intervals and their label is correct. Only the automatic table is affected.

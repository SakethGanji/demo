How this team wants payment numbers: failed = rejected + failed in processing, no test rows, booking date
[told]
Person said, word for word: "failed always means rejected plus failed in processing together, one number. and we never count test rows. and we go by booking date not creation date. always."
So on opx_instr: failed = sts_cd IN ('RJT','FLD') as ONE number; filter tst_ind='N'; group by bk_dt (not crt_ts). Say "Noted" and apply without asking. Optional: show the RJT/FLD split only as detail.

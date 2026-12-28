package com.acme.bank;
public class PaymentClient {
    // calls PaymentsServiceUrl from web.config and posts to reports.bank.example.com:8443
    String url = "https://pay.bank.example.com/svc";
    void run() { exec("/opt/bank/eod/load_gl.sh"); query("SELECT * FROM dbo.Customer"); }
}

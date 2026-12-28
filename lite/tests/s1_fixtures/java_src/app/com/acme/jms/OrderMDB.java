package com.acme.jms;
import javax.ejb.*;
import javax.annotation.Resource;
@MessageDriven(name = "OrderMDB", activationConfig = {
    @ActivationConfigProperty(propertyName = "destinationType", propertyValue = "javax.jms.Queue"),
    @ActivationConfigProperty(propertyName = "destination", propertyValue = "queue/orders"),
    @ActivationConfigProperty(propertyName = "password", propertyValue = "fixture-pw-1")
})
@TransactionAttribute("NOT_SUPPORTED")
public class OrderMDB {
    @Resource(name = "jdbc/OrdersDS", lookup = "java:comp/env/jdbc/OrdersDS")
    Object ds;
    public static final String SQL = "select id, total from orders where status = 'NEW'";
    public static class Helper { public int n() { return 1; } }
    @Schedule(hour = "2", minute = "30")
    public void nightly() { System.out.println("sweep"); }
    public void onMessage(Object m) { System.out.println("got " + SQL); }
}

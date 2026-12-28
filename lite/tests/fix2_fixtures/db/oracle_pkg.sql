-- Oracle sample (PL/SQL package) for outline tests
CREATE SEQUENCE seq_order_id START WITH 5000 INCREMENT BY 10 CACHE 20 NOCYCLE;

CREATE TABLE orders (
  order_id    NUMBER(12)     DEFAULT seq_order_id.NEXTVAL NOT NULL,
  cust_id     VARCHAR2(10)   NOT NULL,
  status      VARCHAR2(1)    DEFAULT 'N' NOT NULL,
  amount      NUMBER(12,2),
  created_at  DATE           DEFAULT SYSDATE,
  note        VARCHAR2(200) NULL,
  CONSTRAINT pk_orders PRIMARY KEY (order_id)
);

CREATE OR REPLACE PACKAGE order_pkg AS
  c_max_amount CONSTANT NUMBER := 99999.99;
  e_too_big EXCEPTION;
  TYPE t_ids IS TABLE OF orders.order_id%TYPE;
  PROCEDURE place_order(p_cust IN orders.cust_id%TYPE, p_amount IN NUMBER, p_id OUT NUMBER);
  FUNCTION fee_for(p_status IN VARCHAR2, p_amount IN NUMBER) RETURN NUMBER;
END order_pkg;
/
CREATE OR REPLACE PACKAGE BODY order_pkg AS
  CURSOR c_open(p_cust orders.cust_id%TYPE) IS
    SELECT order_id, amount FROM orders WHERE cust_id = p_cust AND status = 'N';

  PROCEDURE place_order(p_cust IN orders.cust_id%TYPE, p_amount IN NUMBER, p_id OUT NUMBER) IS
    v_amt orders.amount%TYPE;
  BEGIN
    IF p_amount > c_max_amount THEN
      RAISE e_too_big;
    END IF;
    v_amt := NVL(p_amount, 0);
    INSERT INTO orders (order_id, cust_id, amount) VALUES (seq_order_id.NEXTVAL, p_cust, v_amt)
      RETURNING order_id INTO p_id;
  EXCEPTION
    WHEN e_too_big THEN
      RAISE_APPLICATION_ERROR(-20001, 'amount too big');
    WHEN OTHERS THEN
      ROLLBACK;
      RAISE;
  END place_order;

  FUNCTION fee_for(p_status IN VARCHAR2, p_amount IN NUMBER) RETURN NUMBER IS
  BEGIN
    RETURN DECODE(p_status, 'N', 25, 'H', 40, 10) + ROUND(p_amount * 0.015, 2);
  END fee_for;
END order_pkg;
/
CREATE OR REPLACE PROCEDURE purge_old(p_days IN NUMBER DEFAULT 90) IS
BEGIN
  $IF $$DEBUG $THEN
    NULL;
  $END
  DELETE FROM orders WHERE created_at < SYSDATE - p_days;
END;
/

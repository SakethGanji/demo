CREATE TABLE loan (
  loan_id NUMBER(10) PRIMARY KEY,
  acct_id NUMBER(10) NOT NULL,
  principal NUMBER(18,2) NOT NULL,
  rate NUMBER(7,5) DEFAULT 0.05 NOT NULL,
  opened DATE,
  CONSTRAINT fk_loan_acct FOREIGN KEY (acct_id) REFERENCES account(acct_id)
);
CREATE INDEX ix_loan_acct ON loan (acct_id);
CREATE OR REPLACE FUNCTION calc_penalty(p_days IN NUMBER, p_amt IN NUMBER DEFAULT 0) RETURN NUMBER IS
  v NUMBER;
BEGIN
  IF p_days > 90 THEN
    v := p_amt * 0.04;
  ELSIF p_days >= 30 THEN
    v := p_amt * 0.02;
  ELSE
    v := 0;
  END IF;
  RETURN TRUNC(v, 2);
END calc_penalty;
/
CREATE OR REPLACE PROCEDURE accrue_loans(p_run_date IN DATE, p_count OUT NUMBER) AS
  CURSOR c IS SELECT loan_id, principal, rate FROM loan l, account a WHERE l.acct_id = a.acct_id AND a.status = 'A';
BEGIN
  p_count := 0;
  FOR r IN c LOOP
    UPDATE loan SET principal = principal + ROUND(r.principal * r.rate / 12, 2) WHERE loan_id = r.loan_id;
    INSERT INTO loan_hist (loan_id, run_date) VALUES (r.loan_id, ADD_MONTHS(p_run_date, 0));
    p_count := p_count + 1;
    IF calc_penalty(30, r.principal) > 100 THEN
      RAISE_APPLICATION_ERROR(-20042, 'penalty too high');
    END IF;
  END LOOP;
  audit_pkg.log_event('accrue');
EXCEPTION
  WHEN NO_DATA_FOUND THEN NULL;
  WHEN OTHERS THEN RAISE;
END accrue_loans;
/
CREATE OR REPLACE TRIGGER trg_loan_bi BEFORE INSERT OR UPDATE ON loan FOR EACH ROW
BEGIN
  :NEW.opened := NVL(:NEW.opened, SYSDATE);
END;
/

CREATE OR REPLACE PACKAGE BODY mcs_settle_pkg AS

  PROCEDURE log_error(p_routine IN VARCHAR2, p_code IN NUMBER, p_msg IN VARCHAR2) IS
    PRAGMA AUTONOMOUS_TRANSACTION;
  BEGIN
    INSERT INTO mcs_error_log (log_id, logged_dt, routine, err_code, err_msg)
    VALUES (mcs_errlog_seq.NEXTVAL, SYSDATE, p_routine, p_code, SUBSTR(p_msg, 1, 400));
    COMMIT;
  END log_error;

  FUNCTION get_interchange_bps(p_scheme     IN mcs_interchange_rate.scheme%TYPE,
                               p_card_type  IN mcs_interchange_rate.card_type%TYPE,
                               p_entry_cls  IN mcs_interchange_rate.entry_class%TYPE,
                               p_on_date    IN DATE DEFAULT SYSDATE) RETURN NUMBER IS
    CURSOR c_rate IS
      SELECT bps
        FROM mcs_interchange_rate
       WHERE scheme = p_scheme
         AND card_type = p_card_type
         AND entry_class IN (p_entry_cls, '*')
         AND eff_from <= TRUNC(p_on_date)
         AND (eff_to IS NULL OR eff_to >= TRUNC(p_on_date))
       ORDER BY DECODE(entry_class, '*', 2, 1), eff_from DESC;
    v_bps mcs_interchange_rate.bps%TYPE;
  BEGIN
    OPEN c_rate;
    FETCH c_rate INTO v_bps;
    IF c_rate%NOTFOUND THEN
      v_bps := c_fallback_ic_bps;
    END IF;
    CLOSE c_rate;
    RETURN v_bps;
  END get_interchange_bps;

  FUNCTION calc_interchange_fee(p_scheme     IN mcs_interchange_rate.scheme%TYPE,
                                p_card_type  IN mcs_interchange_rate.card_type%TYPE,
                                p_entry_cls  IN mcs_interchange_rate.entry_class%TYPE,
                                p_amount     IN NUMBER,
                                p_on_date    IN DATE DEFAULT SYSDATE) RETURN NUMBER IS
    v_bps   NUMBER;
    v_fixed mcs_interchange_rate.fixed_cents%TYPE;
  BEGIN
    v_bps := get_interchange_bps(p_scheme, p_card_type, p_entry_cls, p_on_date);
    BEGIN
      SELECT NVL(MAX(fixed_cents), 0)
        INTO v_fixed
        FROM mcs_interchange_rate
       WHERE scheme = p_scheme
         AND card_type = p_card_type
         AND entry_class IN (p_entry_cls, '*')
         AND eff_from <= TRUNC(p_on_date)
         AND (eff_to IS NULL OR eff_to >= TRUNC(p_on_date));
    EXCEPTION
      WHEN NO_DATA_FOUND THEN v_fixed := 0;
    END;
    RETURN ROUND(p_amount * v_bps / 10000) + v_fixed;
  END calc_interchange_fee;

  FUNCTION calc_merchant_fee(p_merchant_id  IN mcs_merchant.merchant_id%TYPE,
                             p_amount_cents IN NUMBER) RETURN NUMBER IS
    v_tier   mcs_merchant.fee_tier%TYPE;
    v_custom mcs_merchant.custom_bps%TYPE;
    v_bps    NUMBER;
    v_fixed  NUMBER;
  BEGIN
    SELECT fee_tier, custom_bps
      INTO v_tier, v_custom
      FROM mcs_merchant
     WHERE merchant_id = p_merchant_id;
    v_bps   := NVL(v_custom, DECODE(v_tier, 'A', 290, 'B', 260, 'C', 225, 'D', 195, 300));
    v_fixed := DECODE(v_tier, 'A', 30, 'B', 25, 'C', 20, 'D', 10, 35);
    RETURN GREATEST(ROUND(p_amount_cents * v_bps / 10000) + v_fixed, c_min_merchant_fee);
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RAISE_APPLICATION_ERROR(-20002, 'unknown merchant ' || p_merchant_id);
  END calc_merchant_fee;

  FUNCTION chargeback_deadline(p_scheme   IN mcs_scheme_param.scheme%TYPE,
                               p_txn_date IN DATE) RETURN DATE IS
    v_days mcs_scheme_param.cb_window_days%TYPE;
  BEGIN
    BEGIN
      SELECT cb_window_days INTO v_days FROM mcs_scheme_param WHERE scheme = p_scheme;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN v_days := NULL;
    END;
    RETURN TRUNC(p_txn_date) + NVL(v_days, c_default_cb_days);
  END chargeback_deadline;

  FUNCTION reserve_pct(p_mcc IN mcs_merchant.mcc%TYPE) RETURN NUMBER IS
  BEGIN
    RETURN DECODE(p_mcc, 5966, 2, 5967, 2, 7995, 5, 0);
  END reserve_pct;

  FUNCTION is_business_day(p_date IN DATE) RETURN NUMBER IS
    v_cnt NUMBER;
  BEGIN
    IF TO_CHAR(p_date, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN
      RETURN 0;
    END IF;
    SELECT COUNT(*) INTO v_cnt FROM mcs_holiday WHERE holiday_dt = TRUNC(p_date);
    RETURN CASE WHEN v_cnt > 0 THEN 0 ELSE 1 END;
  END is_business_day;

  FUNCTION next_business_day(p_date IN DATE, p_days IN NUMBER) RETURN DATE IS
    v_d    DATE := TRUNC(p_date);
    v_left NUMBER;
  BEGIN
    IF NVL(p_days, 0) <= 0 THEN
      WHILE is_business_day(v_d) = 0 LOOP
        v_d := v_d + 1;
      END LOOP;
    ELSE
      v_left := p_days;
      WHILE v_left > 0 LOOP
        v_d := v_d + 1;
        IF is_business_day(v_d) = 1 THEN
          v_left := v_left - 1;
        END IF;
      END LOOP;
    END IF;
    RETURN v_d;
  END next_business_day;

  PROCEDURE settle_merchant(p_merchant_id IN  mcs_merchant.merchant_id%TYPE,
                            p_batch_id    IN  mcs_txn.batch_id%TYPE,
                            p_base_date   IN  DATE,
                            p_settle_id   OUT mcs_settlement.settle_id%TYPE) IS
    v_status  mcs_merchant.status%TYPE;
    v_mcc     mcs_merchant.mcc%TYPE;
    v_sdate   DATE;
    v_gross   NUMBER := 0;
    v_fee     NUMBER := 0;
    v_ic      NUMBER := 0;
    v_count   NUMBER := 0;
    v_reserve NUMBER;
    v_net     NUMBER;
    CURSOR c_txn IS
      SELECT txn_id, scheme, card_type, entry_class, amount_cents, txn_date
        FROM mcs_txn
       WHERE merchant_id = p_merchant_id
         AND batch_id = p_batch_id
         AND status = 'CLEARED'
       ORDER BY txn_id
         FOR UPDATE;
  BEGIN
    p_settle_id := NULL;
    BEGIN
      SELECT status, mcc INTO v_status, v_mcc FROM mcs_merchant WHERE merchant_id = p_merchant_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RAISE_APPLICATION_ERROR(-20002, 'unknown merchant ' || p_merchant_id);
    END;
    IF v_status <> 'A' THEN
      RAISE_APPLICATION_ERROR(-20001, 'merchant not active ' || p_merchant_id);
    END IF;
    v_sdate := next_business_day(p_base_date, 0);
    FOR r IN c_txn LOOP
      v_gross := v_gross + r.amount_cents;
      v_fee   := v_fee + calc_merchant_fee(p_merchant_id, r.amount_cents);
      v_ic    := v_ic + calc_interchange_fee(r.scheme, r.card_type, r.entry_class, r.amount_cents, r.txn_date);
      v_count := v_count + 1;
      UPDATE mcs_txn SET status = 'SETTLED', settle_date = v_sdate WHERE CURRENT OF c_txn;
    END LOOP;
    IF v_count = 0 THEN
      RETURN;
    END IF;
    v_reserve := ROUND(v_gross * reserve_pct(v_mcc) / 100);
    v_net     := v_gross - v_fee - v_reserve;
    INSERT INTO mcs_settlement (settle_id, merchant_id, batch_id, settle_date, txn_count,
                                gross_cents, fee_cents, ic_cost_cents, reserve_cents, net_cents, created_dt)
    VALUES (mcs_settle_seq.NEXTVAL, p_merchant_id, p_batch_id, v_sdate, v_count,
            v_gross, v_fee, v_ic, v_reserve, v_net, SYSDATE)
    RETURNING settle_id INTO p_settle_id;
  EXCEPTION
    WHEN OTHERS THEN
      log_error('settle_merchant', SQLCODE, SQLERRM);
      RAISE;
  END settle_merchant;

  PROCEDURE settle_all(p_batch_id  IN  mcs_txn.batch_id%TYPE,
                       p_base_date IN  DATE,
                       p_done      OUT NUMBER,
                       p_failed    OUT NUMBER) IS
    v_sid mcs_settlement.settle_id%TYPE;
    CURSOR c_merch IS
      SELECT DISTINCT t.merchant_id
        FROM mcs_txn t
       WHERE t.batch_id = p_batch_id
         AND t.status = 'CLEARED'
       ORDER BY t.merchant_id;
  BEGIN
    p_done := 0;
    p_failed := 0;
    FOR m IN c_merch LOOP
      BEGIN
        settle_merchant(m.merchant_id, p_batch_id, p_base_date, v_sid);
        IF v_sid IS NOT NULL THEN
          p_done := p_done + 1;
        END IF;
      EXCEPTION
        WHEN e_merchant_inactive OR e_unknown_merchant THEN
          p_failed := p_failed + 1;
        WHEN OTHERS THEN
          p_failed := p_failed + 1;
          log_error('settle_all', SQLCODE, SQLERRM);
      END;
    END LOOP;
    COMMIT;
  END settle_all;

END mcs_settle_pkg;
/

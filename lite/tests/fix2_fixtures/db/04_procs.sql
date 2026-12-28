USE HarborCore;
GO
CREATE PROCEDURE dbo.sp_assess_monthly_fees @run_date DATE
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @n INT;
    INSERT INTO dbo.LEDGER_ENTRY (ENTRY_ID, ACCT_ID, ENTRY_TYPE, AMOUNT_CENTS, REF)
    SELECT NEXT VALUE FOR dbo.SEQ_LEDGER_ID, a.ACCT_ID, 'FEE_MAINT', -dbo.fn_maint_fee(a.ACCT_TYPE, a.BALANCE_CENTS),
           'MAINT' + CONVERT(CHAR(8), @run_date, 112)
    FROM dbo.ACCOUNT a
    WHERE a.STATUS = 'A' AND dbo.fn_maint_fee(a.ACCT_TYPE, a.BALANCE_CENTS) > 0
      AND NOT EXISTS (SELECT 1 FROM dbo.LEDGER_ENTRY l WHERE l.ACCT_ID = a.ACCT_ID
                      AND l.REF = 'MAINT' + CONVERT(CHAR(8), @run_date, 112));
    SET @n = @@ROWCOUNT;
    UPDATE a SET BALANCE_CENTS = BALANCE_CENTS - dbo.fn_maint_fee(a.ACCT_TYPE, a.BALANCE_CENTS), ROW_VER = ROW_VER + 1
    FROM dbo.ACCOUNT a
    JOIN dbo.LEDGER_ENTRY l ON l.ACCT_ID = a.ACCT_ID AND l.REF = 'MAINT' + CONVERT(CHAR(8), @run_date, 112)
    WHERE a.STATUS = 'A';
    RETURN @n;
END;
GO
CREATE PROCEDURE dbo.sp_post_interest_account @acct_id VARCHAR(12), @run_date DATE
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @type CHAR(3), @status CHAR(1), @bal BIGINT, @acc BIGINT, @rate INT, @daily BIGINT, @post BIGINT, @month_end BIT;
    SELECT @type = ACCT_TYPE, @status = STATUS, @bal = BALANCE_CENTS, @acc = ACCRUED_MICRO
      FROM dbo.ACCOUNT WITH (UPDLOCK) WHERE ACCT_ID = @acct_id;
    IF @status NOT IN ('A','D') OR @bal <= 0 RETURN 0;
    SET @rate = dbo.fn_tier_rate_bp(@type, @bal);
    IF @status = 'D' SET @rate = @rate / 2;
    IF @rate <= 0 RETURN 0;
    SET @daily = dbo.fn_daily_interest_micro(@bal, @rate);
    SET @acc = @acc + @daily;
    SET @post = 0;
    SET @month_end = CASE WHEN DAY(DATEADD(DAY, 1, @run_date)) = 1 THEN 1 ELSE 0 END;
    IF @month_end = 1
    BEGIN
        SET @post = dbo.fn_post_cents(@acc);
        IF @post > 0 SET @acc = 0;
    END
    BEGIN TRANSACTION;
    UPDATE dbo.ACCOUNT SET ACCRUED_MICRO = @acc, BALANCE_CENTS = BALANCE_CENTS + @post, ROW_VER = ROW_VER + 1
     WHERE ACCT_ID = @acct_id;
    INSERT INTO dbo.INTEREST_POSTING (ACCT_ID, RUN_DATE, RATE_BP, DAILY_MICRO, POSTED_CENTS, SOURCE)
    VALUES (@acct_id, @run_date, @rate, @daily, @post, 'SQL');
    IF @post > 0
        INSERT INTO dbo.LEDGER_ENTRY (ENTRY_ID, ACCT_ID, ENTRY_TYPE, AMOUNT_CENTS, REF)
        VALUES (NEXT VALUE FOR dbo.SEQ_LEDGER_ID, @acct_id, 'INTEREST', @post, 'INT' + CONVERT(CHAR(8), @run_date, 112));
    COMMIT TRANSACTION;
    RETURN 1;
END;
GO
CREATE PROCEDURE dbo.sp_run_eod_interest @run_date DATE
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @id VARCHAR(12), @cnt INT, @t DATETIME;
    SET @cnt = 0; SET @t = GETDATE();
    IF EXISTS (SELECT 1 FROM dbo.INTEREST_POSTING WHERE RUN_DATE = @run_date AND SOURCE = 'BATCH')
    BEGIN
        RAISERROR('Batch already posted for %s', 16, 1, @run_date);
        RETURN 9;
    END
    DECLARE cur CURSOR LOCAL FAST_FORWARD FOR
        SELECT ACCT_ID FROM dbo.ACCOUNT WHERE STATUS IN ('A','D') AND BALANCE_CENTS > 0 ORDER BY ACCT_ID;
    OPEN cur; FETCH NEXT FROM cur INTO @id;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        EXEC dbo.sp_post_interest_account @id, @run_date;
        SET @cnt = @cnt + 1;
        FETCH NEXT FROM cur INTO @id;
    END
    CLOSE cur; DEALLOCATE cur;
    INSERT INTO dbo.JOB_AUDIT (JOB_NAME, STARTED_AT, ENDED_AT, ROWS_OUT, RC) VALUES ('sp_run_eod_interest', @t, GETDATE(), @cnt, 0);
    RETURN 0;
END;
GO
CREATE PROCEDURE dbo.sp_apply_payment @pay_ref VARCHAR(24), @acct_id VARCHAR(12), @cents BIGINT, @channel VARCHAR(4)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @limit BIGINT, @result VARCHAR(8);
    IF EXISTS (SELECT 1 FROM dbo.PROCESSED_PAYMENT WHERE PAY_REF = @pay_ref) RETURN 0;
    SET @limit = CASE @channel WHEN 'ACH' THEN 10000000 WHEN 'CARD' THEN 500000 ELSE 0 END;
    SET @result = 'OK';
    IF @limit = 0 SET @result = 'BADCHAN';
    ELSE IF @cents > @limit SET @result = 'OVERLIM';
    ELSE IF NOT EXISTS (SELECT 1 FROM dbo.ACCOUNT WHERE ACCT_ID = @acct_id) SET @result = 'NOACCT';
    ELSE IF EXISTS (SELECT 1 FROM dbo.ACCOUNT WHERE ACCT_ID = @acct_id AND STATUS <> 'A') SET @result = 'INACTIVE';
    IF @result = 'OK'
    BEGIN
        UPDATE dbo.ACCOUNT SET BALANCE_CENTS = BALANCE_CENTS + @cents, ROW_VER = ROW_VER + 1 WHERE ACCT_ID = @acct_id;
        INSERT INTO dbo.LEDGER_ENTRY (ENTRY_ID, ACCT_ID, ENTRY_TYPE, AMOUNT_CENTS, REF)
        VALUES (NEXT VALUE FOR dbo.SEQ_LEDGER_ID, @acct_id, 'DEPOSIT', @cents, @pay_ref);
    END
    INSERT INTO dbo.PROCESSED_PAYMENT (PAY_REF, RESULT_CODE) VALUES (@pay_ref, @result);
    RETURN 0;
END;
GO
CREATE PROCEDURE dbo.sp_purge_audit @keep_days INT = 400
AS
BEGIN
    DELETE FROM dbo.JOB_AUDIT WHERE STARTED_AT < DATEADD(DAY, -@keep_days, GETDATE());
    RETURN @@ROWCOUNT;
END;
GO

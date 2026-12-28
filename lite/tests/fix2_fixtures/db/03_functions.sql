USE HarborCore;
GO
CREATE FUNCTION dbo.fn_overdraft_fee (@acct_type CHAR(3), @amount BIGINT, @balance BIGINT, @count_today INT)
RETURNS INT
AS
BEGIN
    DECLARE @shortfall BIGINT;
    SET @shortfall = @amount - @balance;
    IF @balance < 0 SET @shortfall = @amount;
    IF @shortfall <= 500 RETURN 0;
    IF @count_today >= 3 RETURN 0;
    RETURN CASE @acct_type WHEN 'CHK' THEN 3400 WHEN 'SAV' THEN 1500 ELSE 2500 END;
END;
GO
CREATE FUNCTION dbo.fn_maint_fee (@acct_type CHAR(3), @avg_balance BIGINT)
RETURNS INT
AS
BEGIN
    RETURN CASE
        WHEN @acct_type = 'CHK' THEN CASE WHEN @avg_balance > 150000 THEN 0 ELSE 1200 END
        WHEN @acct_type = 'SAV' THEN CASE WHEN @avg_balance >= 30000 THEN 0 ELSE 500 END
        ELSE CASE WHEN @avg_balance >= 250000 THEN 0 ELSE 1500 END
    END;
END;
GO
CREATE FUNCTION dbo.fn_wire_fee (@acct_type CHAR(3), @is_intl BIT, @amount BIGINT, @balance BIGINT)
RETURNS INT
AS
BEGIN
    DECLARE @fee INT, @sur BIGINT;
    IF @acct_type = 'MMA' AND @balance >= 2500000 RETURN 0;
    SET @fee = CASE WHEN @is_intl = 1 THEN 4500 ELSE 2500 END;
    IF @is_intl = 1 AND @amount > 1000000
    BEGIN
        SET @sur = ((@amount - 1000000) * 10) / 10000;
        IF @sur > 7500 SET @sur = 7500;
        SET @fee = @fee + @sur;
    END
    RETURN @fee;
END;
GO
CREATE FUNCTION dbo.fn_tier_rate_bp (@acct_type CHAR(3), @balance BIGINT)
RETURNS INT
AS
BEGIN
    IF @acct_type = 'SAV'
        RETURN CASE WHEN @balance < 100000 THEN 10 WHEN @balance < 1000000 THEN 50 WHEN @balance < 5000000 THEN 125 ELSE 200 END;
    IF @acct_type = 'MMA'
        RETURN CASE WHEN @balance < 2500000 THEN 150 WHEN @balance < 10000000 THEN 225 ELSE 300 END;
    IF @acct_type = 'CHK'
        RETURN CASE WHEN @balance >= 250000 THEN 5 ELSE 0 END;
    RETURN -1;
END;
GO
CREATE FUNCTION dbo.fn_daily_interest_micro (@balance BIGINT, @rate_bp INT)
RETURNS BIGINT
AS
BEGIN
    RETURN CAST(ROUND(CAST(@balance AS DECIMAL(38,6)) * @rate_bp * 1000000 / 3650000.0, 0) AS BIGINT);
END;
GO
CREATE FUNCTION dbo.fn_post_cents (@accrued_micro BIGINT)
RETURNS BIGINT
AS
BEGIN
    RETURN (@accrued_micro + 500000) / 1000000;
END;
GO

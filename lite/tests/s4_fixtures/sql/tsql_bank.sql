-- Fake core-banking schema (synthetic test fixture)
CREATE TABLE dbo.Customer (
    CustId INT NOT NULL IDENTITY(1,1),
    FullName NVARCHAR(100) NOT NULL,
    Segment CHAR(1) DEFAULT 'R',
    CONSTRAINT PK_Customer PRIMARY KEY CLUSTERED (CustId)
);
GO
CREATE TABLE dbo.Account (
    AcctId INT NOT NULL,
    CustId INT NOT NULL REFERENCES dbo.Customer(CustId),
    Balance DECIMAL(18,2) NOT NULL DEFAULT 0,
    Status VARCHAR(10),
    CONSTRAINT PK_Account PRIMARY KEY (AcctId),
    CONSTRAINT CK_Bal CHECK (Balance > -5000)
);
GO
CREATE UNIQUE NONCLUSTERED INDEX IX_Account_Cust ON dbo.Account (CustId, Status);
GO
CREATE VIEW dbo.vActive AS
SELECT a.AcctId, c.FullName, a.Balance FROM dbo.Account a JOIN dbo.Customer c ON c.CustId = a.CustId WHERE a.Status = 'OPEN';
GO
CREATE FUNCTION dbo.fnFee (@bal DECIMAL(18,2), @tier INT = 1) RETURNS DECIMAL(18,2)
AS
BEGIN
    DECLARE @fee DECIMAL(18,2);
    SET @fee = CASE WHEN @bal >= 100000 THEN 0 WHEN @bal >= 10000 THEN 2.50 ELSE 7.95 END;
    RETURN ROUND(@fee * 1.0825, 2);
END
GO
CREATE PROCEDURE dbo.usp_PostInterest @AcctId INT, @AsOf DATE, @Rate DECIMAL(9,6) = 0.015, @Out INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @bal DECIMAL(18,2), @days INT;  -- 'quoted' CREATE TABLE inside comment
    SELECT @bal = Balance FROM dbo.Account WHERE AcctId = @AcctId;
    IF @bal < 0 BEGIN
        RAISERROR('Overdrawn account', 16, 1);
        RETURN -2;
    END
    SET @days = DATEDIFF(day, DATEADD(month, -1, @AsOf), @AsOf);
    IF @bal >= 1000 AND @days > 27
        UPDATE dbo.Account SET Balance = Balance + FLOOR(@bal * @Rate / 365 * @days * 100) / 100 WHERE AcctId = @AcctId;
    INSERT INTO dbo.AuditLog (AcctId, Msg) SELECT AcctId, 'interest' FROM dbo.vActive WHERE AcctId = @AcctId;
    EXEC dbo.usp_Notify @AcctId, 'posted';
    SELECT @Out = dbo.fnFee(@bal, 2);
    CREATE TABLE #scratch (x INT);
    INSERT INTO #scratch SELECT 1;
    RETURN 0;
END
GO
CREATE PROCEDURE dbo.usp_Notify @AcctId INT, @Msg VARCHAR(50) AS
    INSERT INTO dbo.Outbox (AcctId, Msg) VALUES (@AcctId, @Msg);
GO
CREATE TRIGGER dbo.trg_Account_Audit ON dbo.Account AFTER INSERT, UPDATE AS
BEGIN
    INSERT INTO dbo.AuditLog (AcctId, Msg) SELECT AcctId, 'changed' FROM inserted;
END
GO

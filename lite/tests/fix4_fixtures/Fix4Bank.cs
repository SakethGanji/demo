namespace Fix4.Bank { public class Account { public int Id; public string Owner; public decimal Balance { get; set; } public void Deposit(decimal a) { Balance += a; } public static int Count(string[] xs, int n) { return xs.Length + n; } public class Inner { public void Ping() {} } }
 public interface IAudit { void Log(string m); } public enum Kind { A, B } public struct Pt { public int X; } }

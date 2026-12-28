package p5;
public class Fix5 {
    private int f = 1;
    public Fix5() {}
    public int run(int x) { Runnable r = new Runnable() { public void run() { f++; } }; r.run(); java.util.function.IntSupplier s = () -> f; return s.getAsInt() + x; }
    static class Inner { String name() { return "n"; } }
    public interface Cmp extends Comparable<Fix5> { }
    public int compareTo(Fix5 o) { return 0; }
}

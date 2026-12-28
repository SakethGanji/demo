import java.io.*; import java.util.*;
public class PropDump { static String e(String s) { return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r").replace("\f", "\\f"); }
  public static void main(String[] a) throws Exception { for (String f : a) { Properties p = new Properties();
    try (InputStream in = new FileInputStream(f)) { p.load(in); } catch (Exception x) { System.out.println("ERR"); continue; }
    StringBuilder b = new StringBuilder(); for (String k : new TreeSet<>(p.stringPropertyNames())) b.append(e(k) + "=" + e(p.getProperty(k)) + "\u0001"); System.out.println(b); } } }

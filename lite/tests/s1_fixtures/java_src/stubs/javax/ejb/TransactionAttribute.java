package javax.ejb;
import java.lang.annotation.*;
@Retention(RetentionPolicy.RUNTIME)
public @interface TransactionAttribute { String value() default "REQUIRED"; }

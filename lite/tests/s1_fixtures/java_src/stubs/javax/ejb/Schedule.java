package javax.ejb;
import java.lang.annotation.*;
@Retention(RetentionPolicy.RUNTIME)
public @interface Schedule { String hour() default "0"; String minute() default "0"; String second() default "0"; }

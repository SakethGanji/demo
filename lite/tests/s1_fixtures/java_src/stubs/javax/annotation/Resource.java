package javax.annotation;
import java.lang.annotation.*;
@Retention(RetentionPolicy.RUNTIME)
public @interface Resource { String name() default ""; String lookup() default ""; }

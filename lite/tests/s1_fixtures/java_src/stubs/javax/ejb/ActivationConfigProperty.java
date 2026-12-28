package javax.ejb;
import java.lang.annotation.*;
@Retention(RetentionPolicy.RUNTIME)
public @interface ActivationConfigProperty { String propertyName(); String propertyValue(); }

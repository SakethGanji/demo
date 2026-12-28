package javax.ejb;
import java.lang.annotation.*;
@Retention(RetentionPolicy.RUNTIME)
public @interface MessageDriven { String name() default ""; ActivationConfigProperty[] activationConfig() default {}; }

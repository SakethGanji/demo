# Held-out evaluation set 3 (questions only)

Areas: B1 installers and packed/damaged files, B2 legacy web front ends, B3 JVM deployment descriptors and configuration.
48 questions (16 per area). All samples are synthetic or open-source and live under `/home/user/eval/heldout3/samples/`.

Rules for the answerer
- Use only the sample files themselves. Do not execute any sample.
- If a fact cannot be established from the files, answer exactly `cannot determine` (a few questions are built so that this is the correct answer; a guess there scores zero).
- Scoring tags: `exact` = every requested fact must match; `set` = recall of the requested items (extra wrong items are penalised); `yesno` = yes/no plus the stated justification item.
- Difficulty: E easy, M medium, H hard.

## Sample inventory
B1: `b1-01-acme-suite-2.7.3.msi`, `b1-02-tinyagent-0.9.12.msi`, `b1-03-nsis-devtoolkit-4.2.0.exe`, `b1-04-nsis-fleetagent-1.0.5.exe`, `b1-05-nsis-updater-7.1.exe`, `b1-06-overlay-x64.exe`, `b1-07-upx-x86.exe`, `b1-08-upx-elf-x64`, `b1-09-corrupt-pesig-x64.exe`, `b1-10-truncated-x64.exe`, `b1-11-corrupt-lfanew-x64.exe`, `b1-12-truncated-bundle.jar`, `b1-13-noeocd-bundle.ear`, `b1-14-innosetup-6.2.2.exe`
B2: `b2-01-angular-portal/`, `b2-02-mailbox-backbone/`, `b2-03-claims-jquery/`, `b2-04-orders-knockout-bundle/`, `b2-05-dojo-legacy/`
B3: `b3-01-tomcat-shop.war`, `b3-02-wildfly-shop.ear`, `b3-02-wildfly-standalone-snippet.xml`, `b3-03-legacy-was-wl.ear`, `b3-04-inventory-boot.jar`

(Every path below is relative to `/home/user/eval/heldout3/samples/`.)

## Area B1: installers and packed/damaged files

**B1-01** [M, set] Sample `b1-01-acme-suite-2.7.3.msi`. The package installs a Windows service. Give: the service name, display name, start type, the account it runs as, its command-line arguments, the name and byte size of the executable, and the install sub-directory that executable goes into (relative to the product's install folder).

**B1-02** [H, set] Sample `b1-01-acme-suite-2.7.3.msi`. List every custom action (name), what each one does (the executable and arguments, or the property it sets and to what value), and the condition and relative position in the install sequence where it is scheduled.

**B1-03** [H, yesno] Sample `b1-01-acme-suite-2.7.3.msi`. On a default fresh install (user accepts all defaults, no property overrides, no feature changes), will the "migrate" custom action run? Answer yes or no and name the single table value that decides it.

**B1-04** [M, set] Sample `b1-01-acme-suite-2.7.3.msi`. List every registry value the package writes: hive, key, value name, type and data.

**B1-05** [E, exact] Sample `b1-01-acme-suite-2.7.3.msi`. Which database server host name does the Acme service connect to?

**B1-06** [M, exact] Sample `b1-02-tinyagent-0.9.12.msi`. Give the launch condition (expression and error message), and the full command line, with property values resolved to their defaults, that the custom action runs. Also state which registry hive holds the value that is not under HKLM.

**B1-07** [M, set] Sample `b1-03-nsis-devtoolkit-4.2.0.exe`. List all install sections by their displayed name. State which one is unselected by default and which one cannot be deselected.

**B1-08** [M, set] Sample `b1-04-nsis-fleetagent-1.0.5.exe`. List every registry value the installer writes (key, value name, type, data), assuming the script variable holding the enrollment address is at its initial value.

**B1-09** [H, set] Samples `b1-03-nsis-devtoolkit-4.2.0.exe`, `b1-04-nsis-fleetagent-1.0.5.exe`, `b1-05-nsis-updater-7.1.exe`. For each installer list every external command or document it launches during installation (not uninstallation), with its arguments or target.

**B1-10** [E, exact] Sample `b1-05-nsis-updater-7.1.exe`. Give the default install directory expression, whether it needs administrator rights, and the relative path plus uncompressed byte size of each file it installs.

**B1-11** [M, exact] Sample `b1-03-nsis-devtoolkit-4.2.0.exe`. Which server address does the telemetry feature (TelemetryLevel) report to?

**B1-12** [M, exact] Sample `b1-14-innosetup-6.2.2.exe`. Give the setup-data format version and character encoding of the installer, the application name it presents, the total number of files it contains (including temporary ones), how many of those are language files, and the exact byte size of the file `ISCC.exe` once extracted.

**B1-13** [M, exact] Sample `b1-06-overlay-x64.exe`. Where does the data after the last PE section begin (file offset), how long is it, and what readable settings does it contain (key and value)? What is the total file size?

**B1-14** [H, set] Samples `b1-07-upx-x86.exe`, `b1-08-upx-elf-x64`. For each: which packer, target architecture, the three PE section names (for the PE), the packed file size and the original uncompressed size. For the ELF, also give the version string of the packer and the filesystem paths the original program mentions.

**B1-15** [H, set] Samples `b1-09-corrupt-pesig-x64.exe`, `b1-11-corrupt-lfanew-x64.exe`. Both are damaged. For each, name the exact damaged field and its file offset, say what the correct value would be, and say whether the rest of the file (sections, imports) is still intact and recoverable.

**B1-16** [H, set] Samples `b1-12-truncated-bundle.jar`, `b1-13-noeocd-bundle.ear`, `b1-10-truncated-x64.exe`. For each archive/executable state exactly what part is missing, and which contents remain fully recoverable. For the two archives list entry names with status (complete, partial with how many bytes, lost). For the executable state how many sections the header declares, whether the program's entry-point code is present in the file, and whether the import names can be read.

## Area B2: legacy web front ends

**B2-01** [E, exact] Sample `b2-01-angular-portal/`. Which versions of AngularJS and of the ui-router library are used?

**B2-02** [M, set] Sample `b2-01-angular-portal/`. List every routed state with its URL. What is the default route (where unknown URLs go), and where does `/home` go?

**B2-03** [M, set] Sample `b2-01-angular-portal/`. List every HTTP endpoint the front end calls: method and full path (including the API base).

**B2-04** [M, set] Sample `b2-01-angular-portal/`. Describe authentication and session handling: where the token is stored (storage kind and key), the request header it is sent in, what happens on a 401 response, and which states are public and which are restricted to which roles.

**B2-05** [H, set] Sample `b2-01-angular-portal/`. For the transfer form list every field and each validation rule attached to it (required, patterns, min/max, length limits).

**B2-06** [M, set] Sample `b2-02-mailbox-backbone/`. Give the library versions (jQuery, Underscore, Backbone, Marionette) and the complete route table including what the default (empty) route and the catch-all route do.

**B2-07** [H, set] Sample `b2-02-mailbox-backbone/`. For these operations give the HTTP request actually sent on the wire (method, URL, and any special header): fetching the folder named "sent"; creating a new message; deleting a message with id 42; marking message 42 as read via the model's patch call. Also state what extra header every request carries when a token is present.

**B2-08** [M, set] Sample `b2-02-mailbox-backbone/`. List the client-side validation rules for a message and the values of the three feature flags.

**B2-09** [M, exact] Sample `b2-03-claims-jquery/`. Give the effective values of the API base path, the auth base path, the session cookie name, the page size, the request timeout, the environment name, and the three feature flags (note the configuration is split across files).

**B2-10** [M, set] Sample `b2-03-claims-jquery/`. List every HTTP call: method and full path. Mark any that depend on a feature flag. Which header carries the anti-forgery token, and what happens on HTTP 403?

**B2-11** [H, set] Sample `b2-03-claims-jquery/`. List every form field validation rule of the claim form, including the custom rule and its pattern, plus the names of the registered template helpers.

**B2-12** [H, set] Sample `b2-04-orders-knockout-bundle/`. This is a single concatenated vendor bundle. Which feature flags are enabled (the flags are encoded)? What is the fully assembled orders API base path, the auth base path, and the local-storage key for the token? Which of the order endpoints are actually reachable given the flags?

**B2-13** [H, set] Sample `b2-04-orders-knockout-bundle/`. Give the versions of the bundled libraries you can identify, the token refresh flow (method, path, trigger, retry behaviour), the hash routes and the default route, and the validation rules on the order view-model.

**B2-14** [M, set] Sample `b2-05-dojo-legacy/`. Give the REST root, the login URL, every HTTP call (method and path) the application makes, the session header and where its value comes from, the view hash routes with their fallback, and the feature flags in the configuration module.

**B2-15** [E, exact] Sample `b2-05-dojo-legacy/`. Which exact version of the Dojo toolkit is used?

**B2-16** [M, exact] Sample `b2-01-angular-portal/`. How many minutes does the server keep an idle session alive before invalidating it?

## Area B3: JVM deployment descriptors and configuration

**B3-01** [M, set] Sample `b3-01-tomcat-shop.war`. List every servlet-to-URL mapping (including any that are declared only by annotation in the classes), every filter mapping, and the security constraint on the admin area: protected pattern, HTTP methods, required role, transport guarantee, authentication method and realm, plus the session timeout.

**B3-02** [M, exact] Sample `b3-01-tomcat-shop.war`. Describe the data source declared for the web application: JNDI name as seen by the app, driver class, connection URL, pool maximum (active), maximum idle, wait timeout, and which descriptor declares it versus which declares the reference.

**B3-03** [H, exact] Sample `b3-01-tomcat-shop.war`. What value does the servlet context report for the init parameters `app.env`, `mail.host` and `upload.max.mb`, considering that the same names appear in more than one descriptor? Explain which file wins for each.

**B3-04** [H, exact] Sample `b3-01-tomcat-shop.war`. Assuming no system properties or environment variables override anything, give the effective values after placeholder resolution for: pricing service tax rate, pricing service cache TTL, order service pool max, order service search limit, mailer sender address, mailer SMTP host.

**B3-05** [M, set] Sample `b3-02-wildfly-shop.ear`. List every scheduled job: class, method, and the full schedule expression fields, and whether it is persistent.

**B3-06** [M, set] Sample `b3-02-wildfly-shop.ear` and `b3-02-wildfly-standalone-snippet.xml`. For the message-driven bean give the destination lookup, destination type and acknowledge mode. Name the second queue the application injects and the JNDI entries under which each queue is defined in the server snippet.

**B3-07** [H, exact] Sample `b3-02-wildfly-shop.ear`. For the persistence unit: its name, its data source JNDI name, the managed entity classes, and the effective schema-qualified table name for the `Product` entity and for the `Customer` entity (consider annotations, mapping files and provider properties).

**B3-08** [M, set] Sample `b3-02-wildfly-shop.ear`. List every JAX-RS resource method as HTTP method plus full path relative to the web application root (include the application path).

**B3-09** [H, set] Sample `b3-02-wildfly-shop.ear`. Collect from the descriptors: each declared web context root and the file that declares it; the security domain and virtual host; and everything the deployment-structure file adds, excludes or depends on, at deployment level and for the web sub-deployment.

**B3-10** [H, exact] Samples `b3-02-wildfly-standalone-snippet.xml`, `b3-02-wildfly-shop.ear`. If the environment variable for the database host is not set and the one for the database port is set to 5433, what is the effective JDBC URL of the application's data source, what are its pool min/max, and is the reports data source active?

**B3-11** [M, exact] Sample `b3-02-wildfly-shop.ear`. What is the maximum number of concurrent instances (session pool size) the order message-driven bean will run with?

**B3-12** [H, set] Sample `b3-03-legacy-was-wl.ear`. Using the WebSphere binding files: the binding name of the account bean, the resource bindings for the data source in both the web module and the EJB module, the web module's EJB reference binding and virtual host, the message-driven bean's activation spec and destination bindings, and the group mapping of each security role.

**B3-13** [H, set] Sample `b3-03-legacy-was-wl.ear`. Using the WebLogic descriptors: the web context root (and how it differs from the portable descriptor), data source JNDI mapping, role to principal assignments, session timeout and cookie name, the account bean JNDI name and pool sizes, transaction timeout, and the message-driven bean's destination and connection factory with its pool maximum.

**B3-14** [M, set] Sample `b3-04-inventory-boot.jar`. Describe the fat JAR layout: launcher main class, start class, Spring Boot version, application version, directories for classes and libs, the bundled library JARs, and the layers declared.

**B3-15** [H, exact] Sample `b3-04-inventory-boot.jar`. With the profile that the packaged configuration activates, what are the effective values of: server port, SSL enabled, application page size, application timeout seconds, application greeting, audit feature flag, reorder delay, datasource URL (assuming the DB_URL environment variable is unset), and the exposed management endpoints?

**B3-16** [M, set] Sample `b3-04-inventory-boot.jar`. List the HTTP endpoints exposed by controllers (method and full path), the scheduled tasks with their schedule, and the property placeholders used in the classes with their default values where one is given.

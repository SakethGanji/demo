"""Track B (source and system comprehension) tool registry fragment, merged into lite.tools.LOCAL."""
from .trackb_sql import sql_outline, sql_deps, sql_rules
from .trackb_plsql import sql_seed
from .trackb_shell import script_outline
from .trackb_sched import sched_jobs
from .trackb_config import config_read
from .trackb_bundle import bundle_map
from .trackb_secrets import script_secrets

TRACKB = {f.__name__: f for f in (sql_outline, sql_deps, sql_rules, sql_seed, script_outline, sched_jobs, config_read, bundle_map, script_secrets)}

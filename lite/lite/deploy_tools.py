"""Deploy pack registry fragment (merged into lite.tools.LOCAL)."""
from .deploy_docker import dockerfile_read
from .deploy_helm import helm_read
from .deploy_hcl import hcl_read
from .deploy_ci import ci_read
from .deploy_graph import deploy_graph

DEPLOY = {f.__name__: f for f in (dockerfile_read, helm_read, hcl_read, ci_read, deploy_graph)}

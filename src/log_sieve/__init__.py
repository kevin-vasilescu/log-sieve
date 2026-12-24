"""log-sieve: mine log files into message templates and diff them."""

from log_sieve.diff import diff_results
from log_sieve.mask import mask_message, mask_token
from log_sieve.mine import mine_files

__version__ = "0.1.0"
__all__ = ["__version__", "diff_results", "mask_message", "mask_token", "mine_files"]

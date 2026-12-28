#!/usr/bin/env python3
"""Run the checker: python3 run_payslip_check.py check|explain|rules"""

import sys

from payslip.cli import main

if __name__ == "__main__":
    sys.exit(main())

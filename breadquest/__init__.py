"""Bread Quest: evidence-first job search driven by any AI agent."""
import sys

if sys.version_info < (3, 11):      # tomllib and newer syntax; macOS ships Python 3.9 as /usr/bin/python3
    sys.exit("Bread Quest needs Python 3.11 or newer; this is Python %d.%d (%s).\n"
             "Install it from https://www.python.org/downloads/ (or `brew install python`), then run it as python3.12 "
             "or open a new terminal. Check with: python3 --version" % (sys.version_info[0], sys.version_info[1], sys.executable))

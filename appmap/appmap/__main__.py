"""python3.12 -m appmap <command> [options] -- command to start the app"""
import sys

from .cli import main

sys.exit(main())

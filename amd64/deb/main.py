#!/usr/bin/env python3

from utils import builder

import argparse




def parseArguments ():
    parser = argparse.ArgumentParser ()
    parser.add_argument ("config", help="the yamk configuration file")
    parser.add_argument ("--prune", action="store_true",
                         help="after each stage, prune the docker daemon of every image but the gcc_clone ones, and of the build cache (utils/prune.py)")

    return parser.parse_args ()


def main (args) :
        bld = builder.Builder (args.config, prune=args.prune)
        bld.run ();


if __name__ == "__main__" :
    main (parseArguments ())

"""Active CommunicationMod entry point: C2 v2, Run 70+ transfer phase.

Before launching for the first time, stop the game and finalize Run 69 using
the legacy feedback workflow. Run this script with --prepare to create and
verify a write-once local checkpoint. Historical launchers remain runnable.
"""
from test_connection_c2_v2 import main


if __name__ == "__main__":
    main()

"""Exercise 64 simultaneous buyers in the throwaway shop with Redis up, then down."""
import sys
from pathlib import Path
from tests.integration.burst import main
if __name__=='__main__':main(64,64)

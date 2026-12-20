"""Exercise 64 simultaneous buyers in the throwaway shop with Redis up, then down."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase88'))
from burst import main
if __name__=='__main__':main(64,64)

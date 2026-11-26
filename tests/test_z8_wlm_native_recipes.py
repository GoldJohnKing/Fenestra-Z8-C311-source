"""Selection guards for the pinned independently owned native recipes."""
import sys
import unittest
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'host'))
import z8_wlm_native_recipes as recipes

class NativeRecipes(unittest.TestCase):
 def test_masks(self):
  for value in (0,32,-1,True,1.0,'1'):
   with self.assertRaises(ValueError):recipes.selected(value)

if __name__=='__main__':unittest.main()

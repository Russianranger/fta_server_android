"""Build the authorized server revision from a recorded, stable source tree."""
import data as task
from control_build import module

recipe = module("dk_control_revision2_build", task.REPO / "apps/dk-tier6/build_server.py")
recipe.ROOT = task.DELIVERY / "Server"
recipe.save = lambda name, value: task.save(recipe.ROOT / name, value)
recipe.main()

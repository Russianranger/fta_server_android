"""Build the authorized revision with the shared build lock and input drift checks."""
from release import ROOT, module

if __name__ == "__main__":
    build = module("well_revision_build", "apps/druid-feral/build.py")
    build.ROOT = ROOT
    build.main()

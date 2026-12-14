"""Build the user-authorized server release using the existing configured build and drift guard."""
from release import ROOT, module


if __name__ == "__main__":
    build = module("portal_guarded_build", "apps/druid-feral/build.py")
    build.ROOT = ROOT
    build.main()

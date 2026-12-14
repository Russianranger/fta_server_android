"""Verify live movement rates stay unchanged across repeated config reloads."""
import traceback

from feral_common import ROOT, SERVERS, delivery, digest, save
import native_check as player

REPORT = player.REPORT
REPORT["mode_name"] = "Speed_reload"


def main():
    config = SERVERS["dinklepack"] / "configs/worldserver.conf"
    before = digest(config)
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        with player.base.fixture(1, 1, "Speedcheck") as (client, guid, _):
            speeds = []
            for iteration in range(3):
                if iteration:
                    client.self_command(guid, ".reload config")
                    assert client.field(guid, 54, 45) == 80
                # "all" calls SetSpeed and sends packets; "walk" only assigns the stored rate.
                # Change only the disposable character's multiplier to force a fresh measurement.
                start = len(client.speeds)
                client.self_command(guid, ".modify speed all 0.9")
                client.self_command(guid, ".modify speed all 1")
                client.poll(.5)
                speed = next(r["speed"] for r in reversed(client.speeds[start:]) if r["guid"] == guid)
                assert abs(speed - 7.7) < .001, (iteration, speed)
                speeds.append(speed)
                player.check("Configured 10% run-speed bonus is stable after " + str(iteration) +
                    " config reload(s)", speed)
            assert max(speeds) - min(speeds) < .00001
    assert digest(config) == before, "The check must not change configuration values"
    REPORT.update(config_unchanged=True, expected_run_speed=7.7)


if __name__ == "__main__":
    try:
        main()
        REPORT["passed"] = True
    except Exception:
        REPORT["failure"] = traceback.format_exc()
        raise
    finally:
        save(ROOT / "Reports/Native_Speed_Reload.json", REPORT)

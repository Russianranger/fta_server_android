"""Compile the actual Death Strike glyph branch against deterministic live-data fixtures."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Glyph_Death_Strike_20261017')
VS = Path(r'C:\Program Files\Microsoft Visual Studio\18\Insiders')


def environment():
    script = ROOT / 'Regression' / 'compiler_environment.cmd'
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text('@echo off\ncall "' + str(VS / 'VC/Auxiliary/Build/vcvars64.bat') +
                      '" >nul\nif errorlevel 1 exit /b 1\nset\n', encoding='utf-8')
    raw = subprocess.check_output(['cmd.exe', '/d', '/c', str(script)], text=True)
    return dict(line.split('=', 1) for line in raw.splitlines() if '=' in line and not line.startswith('='))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--baseline', action='store_true')
    args = parser.parse_args()
    data = json.loads(Path(__file__).with_name('live_data_fixture.json').read_text())
    source = REPO / 'src/server/game/Spells/SpellEffects.cpp'
    text = subprocess.check_output(['git', 'show', data['baseline_ref'] + ':src/server/game/Spells/SpellEffects.cpp'],
        cwd=REPO, text=True) if args.baseline else source.read_text(encoding='utf-8')
    start = text.index('                // Death Strike\n', text.index('void Spell::EffectWeaponDmg'))
    end = text.index('                // Obliterate', start)
    branch = text[start:end]
    glyph = next(r for r in data['native']['rows'] if r['ID'] == 59336)
    assert glyph['EffectBasePoints[1]'] + glyph['EffectDieSides[1]'] == 25
    assert glyph['EffectBasePoints[0]'] + glyph['EffectDieSides[0]'] == 1
    assert not data['overrides'], 'Recheck live overrides before using the native fixture'
    ranks = [r for r in data['native']['rows'] if r['ID'] != 59336]
    flags = [r['SpellClassMask[0]'] for r in ranks]
    assert flags and all(f & 0x10 for f in flags)
    template = r'''
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
using uint32 = std::uint32_t;
constexpr int EFFECT_0 = 0, EFFECT_1 = 1, POWER_RUNIC_POWER = 6;
struct Effect { int value; int CalcValue() const { return value; } };
struct SpellInfo { uint32 SpellFamilyFlags[3]; Effect Effects[3]; };
struct AuraEffect { SpellInfo info{{}, {{1}, {25}, {0}}}; SpellInfo const* GetSpellInfo() const { return &info; } };
struct Caster {
    uint32 power; bool glyph; AuraEffect aura;
    AuraEffect const* GetAuraEffect(uint32 id, int effect) const { return glyph && id == 59336 && effect == 0 ? &aura : nullptr; }
    uint32 GetPower(int type) const { return type == POWER_RUNIC_POWER ? power : 0; }
};
template<class T, class U> void AddPct(T& value, U percent) { value += T(value * percent / 100.0f); }
float evaluate(uint32 rawPower, bool glyph, uint32 flags) {
    Caster caster{rawPower, glyph}; auto* m_caster = &caster;
    SpellInfo info{{flags, 0, 0}, {}}; auto const* m_spellInfo = &info;
    float totalDamagePercentMod = 100.0f;
    do {
__BRANCH__
    } while (false);
    if (caster.power != rawPower) std::abort();
    return totalDamagePercentMod;
}
int main() {
    int checks = 0, failures = 0;
    auto check = [&](uint32 rp, bool glyph, uint32 flags, float expected) {
        ++checks; auto actual = evaluate(rp, glyph, flags);
        if (std::abs(actual - expected) > 0.0001f) {
            if (failures++ < 8) std::cout << "RP(raw)=" << rp << " expected " << expected << " got " << actual << '\n';
        }
    };
    for (uint32 flags : {__FLAGS__}) {
        for (uint32 rp = 0; rp <= 1300; ++rp) {
            check(rp, true, flags, 100.0f + std::min(rp / 10.0f, 25.0f));
            check(rp, false, flags, 100.0f);
        }
        check(100, true, 0, 100.0f);
        check(100, true, 1, 100.0f);
    }
    std::cout << checks << " checks; " << failures << " failures\n";
    return failures ? 1 : 0;
}
'''
    # Explicit boundary examples supplement the exhaustive fractional-unit sweep.
    template = template.replace('__BRANCH__', branch).replace('__FLAGS__', ','.join(str(f)+'u' for f in flags))
    folder = ROOT / 'Regression' / ('Before' if args.baseline else 'After')
    folder.mkdir(parents=True, exist_ok=True)
    harness = folder / 'glyph_regression.cpp'
    harness.write_text(template, encoding='utf-8')
    env = environment()
    compiler = shutil.which('cl.exe', path=next(v for k,v in env.items() if k.lower() == 'path'))
    assert compiler, 'MSVC x64 compiler not found after vcvars64'
    exe = folder / 'glyph_regression.exe'
    compile_result = subprocess.run([compiler, '/nologo', '/std:c++20', '/EHsc', '/W4', '/WX',
        '/wd4324', '/Fo' + str(folder / 'glyph_regression.obj'), '/Fe' + str(exe), str(harness)],
        env=env, cwd=folder, capture_output=True, text=True)
    (folder / 'Compile.log').write_text(compile_result.stdout + compile_result.stderr)
    assert compile_result.returncode == 0, compile_result.stdout + compile_result.stderr
    result = subprocess.run([str(exe)], capture_output=True, text=True)
    (folder / 'Result.log').write_text(result.stdout + result.stderr)
    print(result.stdout, end='')
    assert (result.returncode != 0) if args.baseline else (result.returncode == 0)
    print('Original early-cap defect reproduced' if args.baseline else 'Production branch regression passed')


if __name__ == '__main__':
    main()

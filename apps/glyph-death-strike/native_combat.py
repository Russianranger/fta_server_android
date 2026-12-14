"""Check real Death Strike damage packets using a disposable private-phase DK."""
from pathlib import Path
import argparse
import json
import statistics
import struct
import sys
import traceback

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Glyph_Death_Strike_20261017')
sys.path.insert(0,str(REPO/'apps/lightforged-warframe'))
import class_native_validation as base
from native_validation import unpacked


class GlyphClient(base.ClassClient):
    def receive(self):
        opcode,body = super().receive()
        if opcode == 0x250:
            _,at=unpacked(body)
            _,at=unpacked(body,at)
            self.damage[-1]['critical'] = bool(struct.unpack_from('<I',body,at+27)[0] & 2)
            self.damage[-1]['blocked'] = struct.unpack_from('<I',body,at+23)[0]
        return opcode,body


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=('before','after'))
    args=parser.parse_args()
    report=dict(passed=False,stage=args.stage,tests=[],cleanup=[],mode_name='Death_Strike_'+args.stage,
        mode='Actual build-12340 world session and combat packets; private disposable character',
        power_cheat='No rune cost or RP generation: isolates glyph scaling at exact RP values')
    base.ROOT,base.REPORT,base.ClassClient = ROOT,report,GlyphClient
    path=ROOT/'Reports'/('Native_Combat_'+args.stage+'.json')
    try:
        with base.fixture(1,6,'Glyphstrike') as (client,guid,spawn):
            dummy=spawn(31146)
            client.select(guid)
            for command in ('.learn 49924','.learn 201','.additem 25','.setskill 43 400 400'):
                client.command(command)
            client.command('.save')
            items=base.query('SELECT c.slot FROM acore_characters.character_inventory c '
                'JOIN acore_characters.item_instance i ON i.guid=c.item '
                f'WHERE c.guid={guid} AND c.bag=0 AND i.itemEntry=25;')
            assert len(items)==1
            if int(items[0]['slot'])!=15:
                client.send(0x10A,bytes([255,int(items[0]['slot'])]))
                client.poll(.5)
            for command in ('.cheat power on','.cheat cooldown on',
                            '.modify runicpower 100','.debug setvalue 123 200000'):
                client.command(command)
            assert client.field(guid,123)==200000
            samples={}
            for glyph,rp in [(False,0),(False,10),(False,100),(True,0),(True,1),(True,10),(True,25),(True,100)]:
                client.select(guid)
                client.command('.aura 59336' if glyph else '.unaura 59336')
                client.command('.debug setvalue 123 200000')
                hits=[]
                for attempt in range(12):
                    client.select(guid)
                    # Power cheat refills to the current cap each world update.
                    # Set both cap and current value so low RP remains stable.
                    client.command('.debug setvalue 39 '+str(rp*10))
                    client.command('.debug setvalue 31 '+str(rp*10))
                    assert client.field(guid,31)==rp*10
                    start=len(client.damage)
                    client.cast_unit(49924,dummy)
                    client.poll(.45)
                    hit=next((h for h in client.damage[start:] if h['spell']==49924 and h['target']==dummy and
                              h['damage']>0 and not h['critical'] and not h['blocked']),None)
                    if hit:
                        hits.append(dict(damage=hit['damage'],rp_after=client.field(guid,31),attempt=attempt))
                    if len(hits)==3:
                        break
                assert len(hits)==3,('Not enough landed noncritical Death Strikes',glyph,rp,client.cast_results[-8:])
                assert all(h['rp_after']==rp*10 for h in hits),('Fixture did not hold the requested RP',hits)
                value=statistics.mean(h['damage'] for h in hits)
                samples[glyph,rp]=value
                report['tests'].append(dict(glyph=glyph,rp=rp,hits=hits,mean_damage=value))
                base.save(path,report)
                print('Damage:',glyph,rp,round(value,2),flush=True)
            reference=samples[False,0]
            ratios=[]
            for (glyph,rp),value in samples.items():
                expected=1+(min(rp,25)/100 if glyph else 0)
                ratio=value/reference
                ratios.append(dict(glyph=glyph,rp=rp,ratio=ratio,expected=expected,
                    matches=abs(ratio-expected)<.008))
            report['ratios']=ratios
            if args.stage=='before':
                low=next(r for r in ratios if r['glyph'] and r['rp']==10)
                assert low['ratio']>1.23 and not low['matches'],low
                report['original_early_cap_reproduced']=True
            else:
                assert all(r['matches'] for r in ratios),ratios
            report['passed']=True
    except BaseException:
        report['error']=traceback.format_exc()
        raise
    finally:
        report['cleanup_complete']=bool(report['cleanup']) and all(r['complete'] for r in report['cleanup'])
        base.save(path,report)
    assert report['passed'] and report['cleanup_complete']
    print('Native combat and disposable fixture cleanup passed:',args.stage,flush=True)


if __name__=='__main__':
    main()

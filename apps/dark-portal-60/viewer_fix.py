"""Project-local WebGL corrections; do not change the shared DK preview tools or game models."""
import re
from pathlib import Path

VERTEX = """attribute vec3 p;
attribute vec3 n;
attribute vec2 uv;
attribute vec2 uv2;
uniform mat4 vp;
uniform mat4 modelView;
varying vec3 N;
varying vec3 eyeN;
varying vec3 eyeP;
varying vec2 U;
varying vec2 U2;
void main(){
  N=n; U=uv; U2=uv2;
  eyeN=mat3(modelView)*n;
  eyeP=(modelView*vec4(p,1.0)).xyz;
  gl_Position=vp*vec4(p,1.0);
}"""

# M2 special shader 0x8002 = Diffuse_T1_Env + Combiners_Opaque_AddAlpha.
# Base texture remains diffuse; the reflection is an additive alpha-weighted highlight.
# Reference: WebWowViewerCpp commonM2Material.slang, Combiners_Opaque_AddAlpha.
FRAGMENT = """precision highp float;
varying vec3 N;
varying vec3 eyeN;
varying vec3 eyeP;
varying vec2 U;
varying vec2 U2;
uniform sampler2D image;
uniform sampler2D image2;
uniform float blend;
uniform float flatLighting;
uniform float emission;
uniform float ignorealpha;
uniform float texturecount;
uniform float opacity;
uniform float nativeShader;
uniform vec3 color;
void main(){
  vec4 t=texture2D(image,U);
  vec3 highlight=vec3(0.0);
  if(texturecount>1.0){
    if(nativeShader==32770.0){
      vec3 reflected=reflect(normalize(eyeP),normalize(eyeN));
      vec2 environment=reflected.xy*0.5+0.5;
      vec4 second=texture2D(image2,environment);
      highlight=second.rgb*second.a;
    }else{
      t.rgb*=texture2D(image2,U2).rgb;
    }
  }
  t.rgb*=color;
  t.a*=opacity;
  if(blend==1.0&&t.a<.5)discard;
  vec3 normal=normalize(N);
  float key=max(dot(normal,normalize(vec3(.7,-.5,.8))),0.0);
  float fill=max(dot(normal,normalize(vec3(-.2,.8,.4))),0.0);
  float light=mix(.45+.45*key+.18*fill,1.0,flatLighting);
  if(emission>0.0)light=1.0;
  gl_FragColor=vec4(t.rgb*light+highlight,blend==0.0?1.0:ignorealpha==1.0?opacity:t.a);
}"""


def fix(text):
    if '<!-- dark-portal-viewer-v2 -->' in text:
        return text

    def replace(old, new):
        nonlocal text
        assert text.count(old) == 1, ('Shared preview template changed; inspect before patching', old)
        text = text.replace(old, new, 1)

    text, count = re.subn(r'const vs=`[^`]*`;', lambda _: 'const vs=`' + VERTEX + '`;', text)
    assert count == 1
    text, count = re.subn(r'const fs=`[^`]*`;', lambda _: 'const fs=`' + FRAGMENT + '`;', text)
    assert count == 1
    replace("['vp','image','image2','blend'", "['vp','modelView','nativeShader','image','image2','blend'")
    replace('return multiply(proj,view)',
            'gl.uniformMatrix4fv(uniforms.modelView,false,view);return multiply(proj,view)')
    replace('gl.uniform1f(uniforms.blend,m.blend);',
            'gl.uniform1f(uniforms.nativeShader,m.shader||0);gl.uniform1f(uniforms.blend,m.blend);')
    assert text.count('Death Knight Dreadplate') == 2
    text = text.replace('Death Knight Dreadplate', 'Dark Portal Vanguard')
    text = text.replace('Blood Elf models', 'Native equipment review')
    old = '<option value="all">All three sets</option>'
    start = text.index(old)
    end = text.index('</select>', start)
    themes = [('all', 'All armor and weapons'), ('riftbinder', 'Riftbinder'), ('ashtrail', 'Ashtrail'),
              ('gatewatch', 'Gatewatch'), ('firststand', 'Firststand'), ('cloaks', 'Cloaks'),
              ('weapons', 'Weapons and shields')]
    text = text[:start] + ''.join(f'<option value="{key}">{label}</option>' for key, label in themes) + text[end:]
    replace("if(sexFilter.value!=='all'&&sexFilter.value!==sex)return;",
            "if(!s.name.startsWith('weapon_')&&sexFilter.value!=='all'&&sexFilter.value!==sex)return;")
    return '<!-- dark-portal-viewer-v2 -->\n' + text


def apply(directory):
    for name in ('Race_3D_Preview.html', 'Race_3D_Preview_Standalone.html'):
        path = Path(directory) / name
        path.write_text(fix(path.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')

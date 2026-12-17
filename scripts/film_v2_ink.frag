#version 330
uniform vec2 resolution;
uniform float sec, seed, bridge;
uniform sampler2D a,b;
uniform vec4 boxA,boxB;
uniform vec2 cueA,cueB;
out vec4 frag;
float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
float fbm(vec2 p){float v=0.,a=.5;for(int i=0;i<4;i++){v+=a*noise(p);p=p*2.03+vec2(4.7,-3.1);a*=.49;}return v;}
vec4 over(vec4 b,vec3 c,float a){a=clamp(a,0.,1.);float k=b.a*(1.-a);return vec4((c*a+b.rgb*k)/max(a+k,.00001),a+k);}
vec4 title(sampler2D tex,vec4 box,vec2 cue,vec2 uv){
 if(cue.x<0.)return vec4(0.);
 vec2 local=(uv-box.xy)/box.zw;
 if(any(lessThan(local,vec2(0.)))||any(greaterThan(local,vec2(1.))))return vec4(0.);
 float t=cue.x,look=cue.y;
 float torn=smoothstep(.79,.98,t)+.25*(1.-smoothstep(.05,.27,t));
 local.x+=torn*.042*(noise(vec2(floor(local.y*52.),floor(sec*16.)))-.5);
 local.y+=torn*.057*(fbm(local*17.+sec)-.46);
 vec4 m=texture(tex,vec2(local.x,1.-local.y));
 float raw=m.r, softness=m.b,drip=m.a, accent=m.g;
 float stage=t*1.08*2.28;
 float wobble=fbm(local*vec2(9.,6.)+vec2(sec*.21,-sec*.37))-.5;
 float flow=local.x;
 if(look==1.)flow=1.-local.x;
 if(look==3.||look==4.)flow=abs(local.x-.51)*1.85;
 float adv=flow*.46+local.y*.32+wobble*.42;
 float wet=1.-smoothstep(stage-.025,stage+.055,adv);
 float dissolve=clamp((t-.79)/.21,0.,1.);
 float erode= smoothstep(.27,.76,fbm(local*34.+vec2(sec*1.2,-sec*.46))+wobble*.24);
 float glyph=raw*wet*(1.-smoothstep(1.-dissolve,1.13-dissolve,erode));
 float rim=abs(adv-stage);
 float reveal=smoothstep(0.,.045,t)*(1.-smoothstep(.92,1.,t));
 float shell=clamp((softness-raw*.45)*.85,0.,.35)*wet*(1.-dissolve);
 vec3 base=look==1.?vec3(.79,.87,.89):vec3(.96,.906,.79);
 vec3 red=vec3(.97,.046,.045), warm=vec3(1.,.73,.55);
 vec3 accentColor=red;
 if(look==1.)accentColor=vec3(.67,.84,.87);
 else if(look==2.)accentColor=vec3(.92,.45,.16);
 else if(look==4.)accentColor=red;
 float pulse=.5+.5*sin(sec*5.8+look*2.);
 vec3 ink=mix(base,mix(red,vec3(.09,.19,.18),wobble*.55+.23),clamp(t*.42-.12,0.,.25));
 float smear=softness*(1.-smoothstep(.1,.36,abs(wobble)))*wet*.16;
 float alpha=(glyph*.96+shell*.25+smear)*reveal;
 vec3 col=mix(ink,accentColor,accent*smoothstep(.06,.32,t)*.98);
 float edge=exp(-rim*120.)*wet*raw*(.18+.18*pulse);
 vec4 outp=vec4(0.);outp=over(outp,vec3(.022,.008,.012),smoothstep(.012,.29,softness)*.75*wet*reveal*(1.-dissolve));
 outp=over(outp,col,alpha);outp=over(outp,warm,edge*(.38+.30*accent)*reveal);
 // Actual trailing rivulets, not a static red outline.
 float trail=drip*smoothstep(.53,.59,t-.24*(1.-drip))*(1.-smoothstep(.88,1.,t))*reveal;
 outp=over(outp,red,trail*.62);
 // Final beat: ink chars shear, then break into motes and disappear.
 float glitch=smoothstep(.83,.89,t)*(1.-smoothstep(.96,1.,t))*step(.72,hash(vec2(floor(local.y*40.),floor(sec*17.))));
 outp.rgb*=1.-glitch*.78;outp.a*=1.-glitch*.48;
 return outp;
}
void main(){
 vec2 uv=gl_FragCoord.xy/resolution;uv.y=1.-uv.y;float n=fbm(vec2(uv.x*5.-sec*.018,uv.y*7.+sec*.032)+seed);
 float edge=pow(max(0.,(abs(uv.x-.5)-.31)*4.),2.)+pow(max(0.,(abs(uv.y-.5)-.38)*3.),2.);
 float dark=exp(-max(0.,.90-uv.y)*13.)+exp(-max(0.,uv.y-.10)*11.);
 float breath=.55+.45*sin(sec*.72+uv.x*7.);
 vec4 o=vec4(0.);
 // Edge fog breathes; a subtle anamorphic desaturation drifts with bridge tension.
 float fog=dark*(.027+.045*n)*(.75+.25*breath);
 o=over(o,vec3(.19,.22,.20),fog);
 float scratches=step(.81,hash(vec2(floor(sec*3.),seed)))*(1.-smoothstep(.0002,.0013,abs(uv.x-fract(hash(vec2(floor(sec*2.),seed))*91.73+.001*sin(uv.y*8.+sec)))))*edge*.20;
 o=over(o,vec3(.67,.65,.57),scratches);
 float grain=hash(floor(uv*resolution*.24)+floor(sec*18.));
 float ash=step(.9986,grain)*(.16+.25*n);
 o=over(o,mix(vec3(.44,.48,.47),vec3(.50,.045,.05),step(.65,grain)),ash);
 float pulse=exp(-abs(fract(sec*2.)-.5)*25.);
 float bleed=pow(edge,1.4)*(.025+.055*pulse+.025*n);
 o=over(o,vec3(.28,.012,.025),bleed);
 // Five fingertip pressure halos appear only in the clean negative space at selected cuts.
 float printBeat=max(exp(-abs(sec-5.2)*2.2),max(exp(-abs(sec-57.3)*2.2),exp(-abs(sec-103.4)*2.2)));
 for(int i=0;i<5;i++){
  float fi=float(i);float x=.1+fi*.033;float y=.28+fi*.011;
  float r=length((uv-vec2(x,y))*vec2(1.,.72));
  float rings=abs(fract(r*76.+n*.18)-.5);
  float print=(1.-smoothstep(.055,.105,r))*exp(-rings*17.)*printBeat*.27;
  o=over(o,vec3(.26,.16,.14),print);
 }
 o=over(o,vec3(.19,.014,.025),clamp(bridge,0.,1.)*edge*.20);
 o=over(o,vec3(.56,.025,.04),clamp((bridge-.75)*4.,0.,1.)*pow(edge,1.7)*.19);
 o=over(o,vec3(.95,.69,.58),max(0.,.025-abs(bridge-.5))*.8*edge);

 vec4 ta=title(a,boxA,cueA,uv),tb=title(b,boxB,cueB,uv);
 o=over(o,ta.rgb,ta.a);o=over(o,tb.rgb,tb.a);
 frag=o;
}

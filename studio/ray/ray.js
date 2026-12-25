// Трассировка лучей на видеокарте: комната из простых тел, солнце, небо, стекло (гладкое и рифлёное), пыль в луче.
// Единицы: метры, y вверх. Сцена: {boxes:[{c,h,m,r,b,k}], mats:{имя:{…}}, portals:[{o,u,v}], cam, sun, …}. Описание полей в README рядом.
const TYPES = { solid: 0, glass: 1, light: 2 };
const PATS = { none: 0, parquet: 1, plaster: 2, slats: 3, weave: 4, photo: 5, ribs: 6, marble: 7, tile: 8, wood: 9, tape: 10 };
const MAXB = 200, MAXG = 32, MAXM = 48, MAXP = 4;

const COMMON = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DArray;
`;
const VS = `#version 300 es
void main(){ vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(p*2.-1.,0.,1.); }`;

const PT = COMMON + `
layout(std140) uniform Scene { vec4 B[${MAXB * 3}]; vec4 G[${MAXG * 2}]; vec4 M[${MAXM * 3}]; vec4 P[${MAXP * 3}]; };
uniform int nG, nP, spp, bounces, base; uniform uint seed; uniform vec2 res;
uniform vec3 camP, camX, camY, camZ; uniform float focal, focusD, lens; uniform vec2 shift;
uniform vec3 sunD, sunC, skyC; uniform float sunR, fog, skyMode, gobo; uniform sampler2DArray pics; uniform sampler2D goboT; uniform vec4 goboR, lampP; uniform vec3 lampC;
layout(location=0) out vec4 oIrr; layout(location=1) out vec4 oRaw; layout(location=2) out vec4 oRef; layout(location=3) out vec4 oAlb; layout(location=4) out vec4 oNrm;
const float PI=3.14159265, FAR=1e5;
uvec4 rs; uvec4 pcg(uvec4 v){ v=v*1664525u+1013904223u; v.x+=v.y*v.w; v.y+=v.z*v.x; v.z+=v.x*v.y; v.w+=v.y*v.z; v^=v>>16u; v.x+=v.y*v.w; v.y+=v.z*v.x; v.z+=v.x*v.y; v.w+=v.y*v.z; return v; }
vec4 rnd4(){ rs=pcg(rs); return vec4(rs)*(1./4294967296.); }
float h1(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float a=.5,s=0.; for(int i=0;i<4;i++){ s+=a*vn(p); p=p*2.03+17.; a*=.5; } return s; }

struct Hit { float t, tf; vec3 n, p; int id; vec3 l, h; };
bool boxHit(int i, vec3 ro, vec3 rd, float tmax, out float t, out float tf, out vec3 n, out vec3 lp){
  vec4 a=B[i*3], b=B[i*3+1]; float k=B[i*3+2].z; vec3 o=ro-a.xyz, d=rd; float c=a.w, s=b.w;
  if(s!=0.){ o=vec3(c*o.x-s*o.z,o.y,s*o.x+c*o.z); d=vec3(c*d.x-s*d.z,d.y,s*d.x+c*d.z); }
  if(k<.5){
    vec3 m=1./d, q=m*o, w=abs(m)*b.xyz, t1=-q-w, t2=-q+w; float tn=max(max(t1.x,t1.y),t1.z); tf=min(min(t2.x,t2.y),t2.z);
    if(tn>tf||tf<1e-4||tn>tmax) return false;
    if(tn>1e-4){ t=tn; n=-sign(d)*step(t1.yzx,t1.xyz)*step(t1.zxy,t1.xyz); } else { t=tf; n=-sign(d)*step(t2.xyz,t2.yzx)*step(t2.xyz,t2.zxy); }
    if(t>tmax) return false;
  } else if(k<1.5){ vec3 r=b.xyz; vec3 oo=o/r, dd=d/r; float A=dot(dd,dd), Bq=dot(oo,dd), C=dot(oo,oo)-1., D=Bq*Bq-A*C; if(D<0.) return false; D=sqrt(D); t=(-Bq-D)/A; tf=(-Bq+D)/A; if(t<1e-4) t=tf; if(t<1e-4||t>tmax) return false; n=normalize((o+d*t)/(r*r));
  } else { float r=b.x, A=dot(d.xz,d.xz), Bq=dot(o.xz,d.xz), C=dot(o.xz,o.xz)-r*r, D=Bq*Bq-A*C; if(D<0.) return false; D=sqrt(D); float tn=(-Bq-D)/A; tf=(-Bq+D)/A; float y1=(-b.y-o.y)/d.y, y2=(b.y-o.y)/d.y, ya=min(y1,y2), yb=max(y1,y2); float te=max(tn,ya); tf=min(tf,yb); if(te>tf||te<1e-4||te>tmax) return false; t=te; n= tn>ya ? normalize(vec3(o.x+d.x*t,0.,o.z+d.z*t)) : vec3(0.,-sign(d.y),0.); }
  lp=o+d*t; if(s!=0.) n=vec3(c*n.x+s*n.z,n.y,-s*n.x+c*n.z); return true;
}
bool grp(int g, vec3 ro, vec3 m, float tmax){ vec3 a=(G[g*2].xyz-ro)*m, b=(G[g*2+1].xyz-ro)*m, lo=min(a,b), hi=max(a,b); float tn=max(max(lo.x,lo.y),lo.z), tf=min(min(hi.x,hi.y),hi.z); return tn<=tf&&tf>0.&&tn<tmax; }
bool trace(vec3 ro, vec3 rd, inout Hit H){
  H.t=FAR; H.id=-1; vec3 m=1./rd, n, lp; float t,tf;
  for(int g=0;g<nG;g++){ if(!grp(g,ro,m,H.t)) continue; int e=int(G[g*2+1].w); for(int i=int(G[g*2].w);i<e;i++) if(boxHit(i,ro,rd,H.t,t,tf,n,lp)){ H.t=t; H.tf=tf; H.n=n; H.l=lp; H.id=i; } }
  if(H.id<0) return false; H.p=ro+rd*H.t; H.h=B[H.id*3+1].xyz; return true;
}
float ribPhase(vec3 lp, float per){ return fract(lp.x/per); }
vec3 through(vec3 ro, vec3 rd, float dist){   // сколько света проходит: стекло пропускает, остальное закрывает
  vec3 T=vec3(1.), m=1./rd, n, lp; float t,tf;
  for(int g=0;g<nG;g++){ if(!grp(g,ro,m,dist)) continue; int e=int(G[g*2+1].w); for(int i=int(G[g*2].w);i<e;i++) if(boxHit(i,ro,rd,dist,t,tf,n,lp)){
    int mi=int(B[i*3+2].x)*3; float ty=M[mi].w; if(ty>1.5) continue; if(ty<.5) return vec3(0.);
    T*=M[mi].rgb; if(M[mi+1].z==${PATS.ribs}.){ float u=ribPhase(lp,M[mi+1].w)*2.-1.; T*=.62+.62*pow(1.-u*u,2.); } } }
  return T;
}
vec3 sky(vec3 d){
  float e=d.y; vec3 c=mix(vec3(.93,.95,.97),vec3(.42,.60,.86),smoothstep(0.,.75,e)); c=mix(c,vec3(1.,.93,.82),.55*pow(max(dot(d,sunD),0.),6.));
  if(skyMode<.5){ float az=atan(d.x,d.z)*2.6; float r1=.10+.16*fbm(vec2(az*1.7+3.,1.))+.05*fbm(vec2(az*9.,4.)), r2=.02+.10*fbm(vec2(az*2.9+9.,7.));
    if(e<r1){ float sn=smoothstep(.02,.10,e-r1*.62+.05*fbm(vec2(az*14.,e*60.))); vec3 rock=mix(vec3(.46,.53,.62),vec3(.93,.95,.98),sn); c=mix(rock,c,.42); }
    if(e<r2) c=mix(vec3(.50,.57,.56),c,.35); if(e<-.01) c=vec3(.52,.55,.55); }
  return c*skyC;
}
vec3 cosDir(vec3 n, vec2 u){ float r=sqrt(u.x), a=6.2831853*u.y; vec3 s=normalize(abs(n.y)<.9?cross(n,vec3(0,1,0)):cross(n,vec3(1,0,0))), q=cross(n,s); return normalize(s*r*cos(a)+q*r*sin(a)+n*sqrt(max(0.,1.-u.x))); }
vec3 jit(vec3 d, float r, vec2 u){ vec3 s=normalize(abs(d.y)<.9?cross(d,vec3(0,1,0)):cross(d,vec3(1,0,0))), q=cross(d,s); float k=r*sqrt(u.x), a=6.2831853*u.y; return normalize(d+s*k*cos(a)+q*k*sin(a)); }

void surface(inout Hit H, out vec3 alb, out vec3 n, out float rough, out float f0, out vec3 em){
  int mi=int(B[H.id*3+2].x)*3; vec4 a=M[mi], b=M[mi+1], e=M[mi+2]; alb=a.rgb; rough=b.x; f0=b.y; n=H.n; em=vec3(0.);
  if(a.w>1.5) em=e.rgb;
  float bev=B[H.id*3+2].y; vec3 L=H.l, d=H.h-abs(L); 
  if(bev>0.&&B[H.id*3+2].z<.5){ vec3 w=max(vec3(0.),1.-d/bev); w*=w; float c=B[H.id*3].w, s=B[H.id*3+1].w; vec3 nl=vec3(c*n.x-s*n.z,n.y,s*n.x+c*n.z); nl=normalize(nl+sign(L)*w*(1.-abs(nl))); n=vec3(c*nl.x+s*nl.z,nl.y,-s*nl.x+c*nl.z); }
  int pt=int(b.z); float sc=b.w; vec3 q=H.p;
  if(pt==${PATS.parquet}){ vec2 p=mat2(.70710678,-.70710678,.70710678,.70710678)*q.xz/sc; const float K=5.; vec2 c=floor(p); float k=mod(c.x-c.y,2.*K); vec2 uv,id; if(k<K){ uv=vec2(p.x-(c.x-k),p.y-c.y); id=vec2(c.x-k,c.y); } else { float o=2.*K-1.-k; uv=vec2(p.y-(c.y-o),p.x-c.x); id=vec2(c.x+.5,c.y-o); }
    float r=h1(id*1.7+3.), g=fbm(vec2(uv.x*1.1+r*40.,uv.y*9.+r*17.)), g2=vn(vec2(uv.x*2.5+r*90.,uv.y*46.)); alb*=mix(.80,1.16,r)*mix(.80,1.16,g)*mix(.94,1.05,g2); alb*=mix(vec3(1.),vec3(1.05,.98,.90),h1(id+7.));
    float ed=min(min(uv.y,1.-uv.y),min(uv.x,K-uv.x)); alb*=mix(.42,1.,smoothstep(0.,.035,ed)); rough*=mix(.8,1.3,g); }
  else if(pt==${PATS.plaster}){ vec2 p=abs(n.y)>.5?q.xz:abs(n.x)>.5?q.zy:q.xy; alb*=.965+.07*fbm(p*sc); }
  else if(pt==${PATS.slats}){ vec2 p=abs(n.x)>.5?q.zy:q.xy; float u=fract(p.x/sc), id=floor(p.x/sc); alb*=mix(.86,1.1,h1(vec2(id,3.)))*mix(.88,1.1,fbm(vec2(p.x*60.+id*9.,p.y*2.))); float g=smoothstep(.0,.10,min(u,1.-u)); alb*=mix(.18,1.,g); vec3 tx=abs(n.x)>.5?vec3(0,0,1):vec3(1,0,0); n=normalize(n+tx*(u-.5)*.5*step(.1,min(u,1.-u))); }
  else if(pt==${PATS.weave}){ vec2 p=(abs(n.y)>.5?q.xz:abs(n.x)>.5?q.zy:q.xy)/sc; float w=sin(p.x*6.283)*sin(p.y*6.283); alb*=.95+.05*w+.10*(fbm(p*.35)-.5); }
  else if(pt==${PATS.photo}){ vec3 Lh=L/H.h; vec2 uv=abs(H.n.y)>.5?vec2(Lh.x,-Lh.z):(H.h.x>H.h.z?vec2(Lh.x*(H.n.z<0.?-1.:1.),Lh.y):vec2(Lh.z*(H.n.x>0.?-1.:1.),Lh.y)); vec3 tx=texture(pics,vec3(uv.x*.5+.5,.5-uv.y*.5,sc)).rgb; tx=pow(tx,vec3(2.2)); if(e.x>0.){ em=tx*e.x; alb=vec3(.02); } else { vec2 p=abs(H.n.z)>.5?q.xy:q.zy; alb=tx*a.rgb*(.965+.07*fbm(p*3.)); } }
  else if(pt==${PATS.marble}){ vec2 p=(abs(n.y)>.5?q.xz:abs(n.x)>.5?q.zy:q.xy)*sc; float v=abs(fbm(p+2.*vec2(fbm(p*1.3),fbm(p*1.3+9.)))-.5); alb*=mix(.55,1.,smoothstep(0.,.07,v))*(.94+.08*fbm(p*5.)); }
  else if(pt==${PATS.tile}){ vec2 p=(abs(n.y)>.5?q.xz:abs(n.x)>.5?q.zy:q.xy)/sc; vec2 u=fract(p); float g=min(min(u.x,1.-u.x),min(u.y,1.-u.y)); alb*=mix(.7,1.,smoothstep(0.,.012,g))*mix(.96,1.03,h1(floor(p))); }
  else if(pt==${PATS.tape}){ bool hz=H.h.x>H.h.y; float l=hz?q.x:q.y, a1=hz?(abs(n.y)>.5?L.z/H.h.z:L.y/H.h.y):L.x/H.h.x, u=fract(l/.1); float w=abs(u-.5)>.455?1.:0.; float big=abs(fract(l/.5)-.5)>.49?1.:0.; if(big>.5||(w>.5&&a1>.1)) alb*=.06; }
  else if(pt==${PATS.wood}){ vec2 p=abs(n.y)>.5?q.xz:abs(n.x)>.5?q.zy:q.xy; alb*=mix(.78,1.14,fbm(vec2(p.x*2.2,p.y*30.)*sc)); }
}
float goboAt(Hit H){ if(gobo<.5||int(B[H.id*3+2].w)!=1) return 1.; vec3 L=H.l; vec2 p=abs(H.n.y)>.5?H.p.xz:abs(H.n.x)>.5?H.p.zy:H.p.xy; vec2 uv=(p-goboR.xy)/goboR.zw; if(uv.x<0.||uv.y<0.||uv.x>1.||uv.y>1.) return texture(goboT,vec2(.001)).r; return texture(goboT,vec2(uv.x,1.-uv.y)).r; }
vec3 direct(Hit H, vec3 n, out vec3 sun){
  vec4 r=rnd4(); vec3 o=H.p+H.n*2e-3, d=jit(sunD,sunR,r.xy), L=vec3(0.); float c=dot(n,d); sun=vec3(0.);
  if(c>0.&&dot(H.n,d)>0.){ float gb=goboAt(H); if(gb>.002) sun=through(o,d,60.)*sunC*c*gb; }
  if(nP>0){ int k=min(int(r.z*float(nP)),nP-1); vec4 u=rnd4(); vec3 q=P[k*3].xyz+P[k*3+1].xyz*u.x+P[k*3+2].xyz*u.y, v=q-o; float D2=dot(v,v), D=sqrt(D2); v/=D; vec3 pn=cross(P[k*3+1].xyz,P[k*3+2].xyz); float A=length(pn); pn/=A; float cs=dot(n,v), cl=abs(dot(pn,v)); if(cs>0.&&dot(H.n,v)>0.) L+=through(o,v,D+.6)*sky(v)*cs*cl*A/(max(D2,.04)*PI)*float(nP)*vec3(P[k*3].w,P[k*3+1].w,P[k*3+2].w); }
  if(lampC.x>0.){ vec4 u=rnd4(); vec3 v=lampP.xyz+jit(vec3(0,1,0),2.,u.xy)*lampP.w*u.z-o; float D=length(v); v/=D; float cs=dot(n,v); if(cs>0.&&dot(H.n,v)>0.) L+=through(o,v,max(D-lampP.w*.5,.01))*lampC*cs/max(D*D,.02); }
  return L;
}
void main(){
  vec4 irr=vec4(0.), raw=vec4(0.), ref=vec4(0.), al=vec4(0.), nr=vec4(0.);
  for(int s=0;s<spp;s++){
    rs=uvec4(uvec2(gl_FragCoord.xy),seed,uint(s)*7919u+13u); rnd4(); vec4 r=rnd4(); vec4 r2=rnd4();
    vec2 j=vec2(r.x<.5?sqrt(2.*r.x)-1.:1.-sqrt(2.-2.*r.x), r.y<.5?sqrt(2.*r.y)-1.:1.-sqrt(2.-2.*r.y))*.75;
    vec2 px=(gl_FragCoord.xy+j-res*.5)/res.y*2.+shift; vec3 rd=normalize(camX*px.x+camY*px.y+camZ*focal), ro=camP;
    if(lens>0.){ float a=6.2831853*r.z, k=lens*sqrt(r.w); vec3 fp=ro+rd*(focusD/dot(rd,camZ)); ro+=(camX*cos(a)+camY*sin(a))*k; rd=normalize(fp-ro); }
    vec3 ro0=ro, rd0=rd; vec3 thr=vec3(1.); int mode=0; bool got=false, sh=true, pane=false; float T0=30.; int b=0; Hit H;   // mode 0: ещё не было тела, 1: рассеянный, 2: отражение
    for(int step=0;step<22&&b<=bounces;step++){
      if(!trace(ro,rd,H)){ if(sh||nP==0){ vec3 c=min(thr*sky(rd),vec3(9.)); if(mode==0){ raw.rgb+=c; al.rgb+=vec3(.5); al.w+=30.; raw.w+=1.; nr.xyz+=-rd; got=true; } else if(mode==1) irr.rgb+=c; else ref.rgb+=c; } break; }
      int mi=int(B[H.id*3+2].x)*3; float ty=M[mi].w;
      if(ty>.5&&ty<1.5){ float cs=abs(dot(rd,H.n)), F=.04+.96*pow(1.-cs,5.); F=2.*F/(1.+F); 
        if(mode==0&&!pane){ pane=true; if(((s+base)&3)==3){ thr*=F*4.; rd=reflect(rd,H.n); ro=H.p+H.n*2e-3; mode=2; got=true; sh=true; continue; } thr*=(1.-F)*1.3333; }
        thr*=M[mi].rgb; vec3 q=ro+rd*(H.tf+2e-3); if(M[mi+1].z==${PATS.ribs}.){ float u=ribPhase(H.l,M[mi+1].w)*2.-1.; float a=u*M[mi+1].x+(rnd4().x-.5)*.05; float ca=cos(a), sa=sin(a); rd=normalize(vec3(ca*rd.x+sa*rd.z,rd.y,-sa*rd.x+ca*rd.z)); if(mode==0){ float edge=abs(u); thr*=mix(1.,.72,pow(edge,6.)); } }
        ro=q; continue; }
      vec3 alb,n,em; float rough,f0; surface(H,alb,n,rough,f0,em); if(dot(n,rd)>0.) n=H.n;
      if(!got){ got=true; al.rgb+=alb; al.w+=min(length(H.p-camP),30.); raw.w+=1.; nr.xyz+=n; T0=length(H.p-ro0); }
      if(ty>1.5||em.x+em.y+em.z>0.){ if(sh){ vec3 c=min(thr*em,vec3(14.)); if(mode==0) raw.rgb+=c; else if(mode==1) irr.rgb+=c; else ref.rgb+=c; } if(ty>1.5) break; }
      float F=f0+(1.-f0)*pow(1.-max(dot(-rd,n),0.),5.)*(1.-rough*.7), pr=f0<=0.?0.:clamp(F,mode==0?.25:.0,.92);
      if(f0>0.&&rnd4().x<pr){ thr*=F/pr*(f0>.5?alb/max(max(alb.x,alb.y),alb.z):vec3(1.)); rd=jit(reflect(rd,n),rough*rough*2.2,rnd4().xy); if(dot(rd,H.n)<=0.) rd=reflect(rd,H.n); ro=H.p+H.n*2e-3; if(mode==0) mode=2; sh=true; b++; continue; }
      thr*=(1.-F)/(1.-pr); bool prim=mode==0; if(prim) mode=1; else thr*=alb;
      vec3 sun, L=direct(H,n,sun); if(prim){ raw.rgb+=thr*alb*sun; irr.rgb+=thr*min(L,vec3(8.)); } else { vec3 c=min(thr*(L+sun),vec3(6.)); if(mode==1) irr.rgb+=c; else ref.rgb+=c; }
      ro=H.p+H.n*2e-3; rd=cosDir(n,rnd4().xy); if(dot(rd,H.n)<=0.) break; sh=false; b++; if(prim==false&&max(max(thr.x,thr.y),thr.z)<.02) break;
    }
    if(fog>0.){ float T=min(T0,14.), k=r2.x*T; vec3 q=ro0+rd0*k; vec3 v=through(q,jit(sunD,sunR,r2.yz),60.); float ph=.35+.65*pow(max(dot(rd0,sunD),0.),3.); nr.w+=dot(v,vec3(.333))*T*fog*ph; }
  }
  oIrr=irr; oRaw=raw; oRef=ref; oAlb=al; oNrm=nr;
}`;

const ATROUS = COMMON + `
uniform sampler2D src, alb, nrm, rawT; uniform float stepW, count, kind; uniform vec2 texel; out vec4 o;
void main(){ ivec2 p=ivec2(gl_FragCoord.xy), sz=textureSize(src,0); float c1=max(texelFetch(rawT,p,0).w,1.); vec4 a0=texelFetch(alb,p,0)/c1, n0=texelFetch(nrm,p,0)/c1; vec4 c0=texelFetch(src,p,0); float l0=dot(c0.rgb,vec3(.3,.6,.1));
  float ker[3]=float[3](.375,.25,.0625); vec4 s=vec4(0.); float w=0.; int st=int(stepW);
  for(int y=-2;y<=2;y++) for(int x=-2;x<=2;x++){ ivec2 q=p+ivec2(x,y)*st; if(q.x<0||q.y<0||q.x>=sz.x||q.y>=sz.y) continue; float c2=max(texelFetch(rawT,q,0).w,1.); vec4 a=texelFetch(alb,q,0)/c2, n=texelFetch(nrm,q,0)/c2, c=texelFetch(src,q,0);
    float k=ker[abs(x)]*ker[abs(y)]; if(kind<1.5){ vec3 dn=n.xyz-n0.xyz; k*=exp(-dot(dn,dn)*30.)*exp(-abs(a.w-a0.w)/(.012*stepW*max(a0.w*.25,.35)+.004)); if(kind>.5){ float l=dot(c.rgb,vec3(.3,.6,.1)); k*=exp(-abs(l-l0)/(.9*max(l0,l)+.05*count)); } } else k*=exp(-abs(a.w-a0.w)/(.10*stepW+.1));
    s+=c*k; w+=k; } o=s/max(w,1e-6); }`;

const FINAL = COMMON + `
uniform sampler2D irr, raw, ref, alb, nrm, fogT; uniform float count, exposure, warm, contrast, sat; uniform vec3 fogC; uniform uint seed; uniform float grain; out vec4 o;
uint h(uint x){ x^=x>>16; x*=0x7feb352du; x^=x>>15; x*=0x846ca68bu; x^=x>>16; return x; }
vec3 film(vec3 x){ x=max(x,0.); vec3 a=x*(x*2.51+.03), b=x*(x*2.43+.59)+.14; return a/b; }
void main(){ ivec2 p=ivec2(gl_FragCoord.xy); vec3 c=(texelFetch(irr,p,0).rgb*texelFetch(alb,p,0).rgb/max(texelFetch(raw,p,0).w,1.)+texelFetch(raw,p,0).rgb+texelFetch(ref,p,0).rgb)/count; c+=texelFetch(fogT,p,0).w/count*fogC;
  c*=exposure*mix(vec3(1.),vec3(1.05,1.,.93),warm); float l=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(l),c,sat); c=film(c*.78); c=pow(c,vec3(1./2.2)); c=mix(c,c*c*(3.-2.*c),contrast);
  float g=(float(h(uint(p.x)+h(uint(p.y)+h(seed)))&65535u)/65535.-.5)*grain; o=vec4(c+g,1.); }`;

export class Ray {
  constructor(canvas, w, h) {
    this.w = w; this.h = h; canvas.width = w; canvas.height = h; const gl = this.gl = canvas.getContext("webgl2", { antialias: false, preserveDrawingBuffer: true, alpha: false, powerPreference: "high-performance" });
    for (const e of ["EXT_color_buffer_float", "EXT_float_blend"]) if (!gl.getExtension(e)) throw new Error("нет " + e);
    this.pt = this.prog(PT); this.at = this.prog(ATROUS); this.fi = this.prog(FINAL); this.vao = gl.createVertexArray(); gl.bindVertexArray(this.vao);
    this.acc = this.target(5); this.tmp = [0, 1, 2, 3].map(() => this.target(1, "RGBA16F"));
    this.ubo = gl.createBuffer(); gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, this.ubo); gl.uniformBlockBinding(this.pt.p, gl.getUniformBlockIndex(this.pt.p, "Scene"), 0);
    this.data = new Float32Array((MAXB * 3 + MAXG * 2 + MAXM * 3 + MAXP * 3) * 4); this.pics = this.tex3([]); this.gobo = this.tex1(null);
  }
  prog(fs) {
    const gl = this.gl, p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, fs]]) { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); gl.attachShader(p, x); }
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); } return { p, u };
  }
  target(n, kind = "RGBA32F") {
    const gl = this.gl, f = gl.createFramebuffer(), t = []; gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    for (let i = 0; i < n; i++) { const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.texStorage2D(gl.TEXTURE_2D, 1, gl[kind], this.w, this.h); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, x, 0); t.push(x); }
    gl.drawBuffers(t.map((_, i) => gl.COLOR_ATTACHMENT0 + i)); return { f, t };
  }
  tex3(images, S = 1536) {
    const gl = this.gl, x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D_ARRAY, x); const n = Math.max(1, images.length); gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 11, gl.RGBA8, S, S, n);
    images.forEach((im, i) => { const c = new OffscreenCanvas(S, S), g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(im, 0, 0, S, S); gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, i, S, S, 1, gl.RGBA, gl.UNSIGNED_BYTE, c); });
    gl.generateMipmap(gl.TEXTURE_2D_ARRAY); gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); return x;
  }
  tex1(src) { const gl = this.gl, x = this.gobo || gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); if (src) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255])); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); this.gobo = x; return x; }
  setPics(images, size) { this.gl.deleteTexture(this.pics); this.pics = this.tex3(images, size); }
  setGobo(canvas) { this.tex1(canvas); }
  upload(S) {
    const gl = this.gl, D = this.data; D.fill(0); const names = Object.keys(S.mats), at = { m: MAXB * 3 + MAXG * 2, g: MAXB * 3, p: MAXB * 3 + MAXG * 2 + MAXM * 3 };
    if (names.length > MAXM) throw new Error("много материалов"); names.forEach((n, i) => { const m = S.mats[n], o = (at.m + i * 3) * 4; D.set([...(m.color || [.8, .8, .8]), TYPES[m.type || "solid"], m.rough ?? .5, m.spec ?? 0, PATS[m.pattern || "none"], m.scale ?? 1, ...(m.emit || [0, 0, 0]), 0], o); });
    // группы: соседние тела вместе, чтобы луч пропускал их разом
    const bs = S.boxes.filter((b) => !b.off); if (bs.length > MAXB) throw new Error("много тел: " + bs.length); const by = new Map(); bs.forEach((b) => { const k = b.g ?? "_" + Math.floor(by.size); if (!by.has(k)) by.set(k, []); by.get(k).push(b); });
    let i = 0, g = 0; if (by.size > MAXG) throw new Error("много групп: " + by.size);
    for (const list of by.values()) { const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9], a = i;
      for (const b of list) { const r = b.r || 0, c = Math.cos(r), s = Math.sin(r), h = b.h, mi = names.indexOf(b.m); if (mi < 0) throw new Error("нет материала " + b.m); D.set([...b.c, c, ...h, s, mi, b.b ?? .004, b.k === "ball" ? 1 : b.k === "tube" ? 2 : 0, b.sign ? 1 : 0], i * 12);
        const ex = Math.abs(c) * h[0] + Math.abs(s) * h[2], ez = Math.abs(s) * h[0] + Math.abs(c) * h[2], e = b.k === "tube" ? [h[0], h[1], h[0]] : [ex, h[1], ez]; for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], b.c[k] - e[k] - 1e-3); hi[k] = Math.max(hi[k], b.c[k] + e[k] + 1e-3); } i++; }
      D.set([...lo, a, ...hi, i], (at.g + g * 2) * 4); g++; }
    (S.portals || []).forEach((p, k) => D.set([...p.o, [].concat(p.gain ?? 1)[0], ...p.u, [].concat(p.gain ?? 1)[1] ?? p.gain ?? 1, ...p.v, [].concat(p.gain ?? 1)[2] ?? p.gain ?? 1], (at.p + k * 3) * 4)); gl.bindBuffer(gl.UNIFORM_BUFFER, this.ubo); gl.bufferData(gl.UNIFORM_BUFFER, D, gl.DYNAMIC_DRAW); this.nG = g; this.nP = (S.portals || []).length;
  }
  async wait() { const gl = this.gl, f = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0); gl.flush(); for (;;) { const r = gl.clientWaitSync(f, 0, 0); if (r === gl.ALREADY_SIGNALED || r === gl.CONDITION_SATISFIED) break; if (gl.isContextLost()) throw new Error("видеокарта сбросила работу"); await new Promise((k) => setTimeout(k, 2)); } gl.deleteSync(f); }
  bind(pr, name, tex, unit, target) { const gl = this.gl; gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(target || gl.TEXTURE_2D, tex); if (pr.u[name] !== undefined) gl.uniform1i(pr.u[name], unit); }
  /** sceneAt(t) возвращает сцену на момент t. passes проходов по spp лучей; каждый проход берёт свой момент выдержки: отсюда смаз. */
  async frame(sceneAt, t, { passes = 12, spp = 4, shutter = 0, n = 0, bounces = 3, clean = 5 } = {}) {
    const gl = this.gl, u = this.pt.u; gl.bindFramebuffer(gl.FRAMEBUFFER, this.acc.f); gl.viewport(0, 0, this.w, this.h); gl.disable(gl.BLEND); for (let i = 0; i < 5; i++) gl.clearBufferfv(gl.COLOR, i, [0, 0, 0, 0]);
    let S; const count = passes * spp;
    for (let k = 0; k < passes; k++) {
      S = sceneAt(t + shutter * ((k + .5) / passes - .5)); if (k === 0 || shutter) this.upload(S); gl.useProgram(this.pt.p); gl.bindFramebuffer(gl.FRAMEBUFFER, this.acc.f); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      const c = S.cam, z = norm(sub(c.to, c.from)), x0 = norm(cross(z, [0, 1, 0])), y0 = cross(x0, z), a = c.roll || 0, x = add(mul(x0, Math.cos(a)), mul(y0, Math.sin(a))), y = add(mul(y0, Math.cos(a)), mul(x0, -Math.sin(a))), L = S.sun || {};
      gl.uniform3fv(u.camP, c.from); gl.uniform3fv(u.camX, x); gl.uniform3fv(u.camY, y); gl.uniform3fv(u.camZ, z); gl.uniform1f(u.focal, 1 / Math.tan((c.fov || 60) * Math.PI / 360)); gl.uniform1f(u.focusD, c.focus || 3); gl.uniform1f(u.lens, c.lens || 0); gl.uniform2fv(u.shift, c.shift || [0, 0]);
      gl.uniform2f(u.res, this.w, this.h); gl.uniform1i(u.nG, this.nG); gl.uniform1i(u.nP, this.nP); gl.uniform1i(u.spp, spp); gl.uniform1i(u.bounces, bounces); gl.uniform1i(u.base, k * spp); gl.uniform1ui(u.seed, (n * 977 + k * 131 + 7) >>> 0);
      gl.uniform3fv(u.sunD, norm(L.dir || [.5, .6, .4])); gl.uniform3fv(u.sunC, L.color || [9, 8, 6.6]); gl.uniform1f(u.sunR, L.size ?? .012); gl.uniform3fv(u.skyC, S.sky || [1.6, 1.6, 1.6]); gl.uniform1f(u.skyMode, S.plainSky ? 1 : 0); gl.uniform1f(u.fog, S.fog || 0);
      gl.uniform1f(u.gobo, S.gobo ? 1 : 0); gl.uniform4fv(u.lampP, [...(S.lamp?.at || [0, 0, 0]), S.lamp?.size ?? .1]); gl.uniform3fv(u.lampC, S.lamp?.color || [0, 0, 0]); if (S.gobo) gl.uniform4fv(u.goboR, S.gobo); this.bind(this.pt, "pics", this.pics, 0, gl.TEXTURE_2D_ARRAY); this.bind(this.pt, "goboT", this.gobo, 1); // плитками: длинный проход видеокарта обрывает
      const tw = 540, th = Math.ceil(850 / spp / 32) * 32; gl.enable(gl.SCISSOR_TEST); let q = 0; for (let ty = 0; ty < this.h; ty += th) for (let tx = 0; tx < this.w; tx += tw) { gl.scissor(tx, ty, tw, th); gl.drawArrays(gl.TRIANGLES, 0, 3); if (++q % 2 === 0) await this.wait(); } gl.disable(gl.SCISSOR_TEST); await this.wait();
    }
    gl.disable(gl.BLEND); const [T0, T1, T2, T3] = this.tmp, A = this.acc.t;
    const smooth = (src, a, b, steps, kind) => { let s = src; steps.forEach((w, i) => { const d = i % 2 ? b : a, p = this.at; gl.useProgram(p.p); gl.bindFramebuffer(gl.FRAMEBUFFER, d.f); this.bind(p, "src", s, 0); this.bind(p, "alb", A[3], 1); this.bind(p, "nrm", A[4], 2); this.bind(p, "rawT", A[1], 3); gl.uniform1f(p.u.stepW, w); gl.uniform1f(p.u.count, count); gl.uniform1f(p.u.kind, kind); gl.drawArrays(gl.TRIANGLES, 0, 3); s = d.t[0]; }); return s; };
    const st = [1, 2, 4, 8, 16, 24].slice(0, clean), irr = clean ? smooth(A[0], T0, T1, st, 0) : A[0]; let keep = irr === T0.t[0] ? T0 : T1, other = keep === T0 ? T1 : T0; const ref = clean ? smooth(A[2], other, T2, [1, 2, 4, 8], 1) : A[2]; const o2 = ref === T2.t[0] ? other : T2; const fg = S.fog ? smooth(A[4], T3, o2, [2, 4, 8], 2) : A[4];
    const p = this.fi, G = S.look || {}; gl.useProgram(p.p); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, this.w, this.h); [["irr", irr], ["raw", A[1]], ["ref", ref], ["alb", A[3]], ["nrm", A[4]], ["fogT", fg]].forEach(([k, x], i) => this.bind(p, k, x, i));
    gl.uniform1f(p.u.count, count); gl.uniform1f(p.u.exposure, G.exposure ?? 1); gl.uniform1f(p.u.warm, G.warm ?? .5); gl.uniform1f(p.u.contrast, G.contrast ?? .25); gl.uniform1f(p.u.sat, G.sat ?? 1); gl.uniform3fv(p.u.fogC, S.fogColor || [1, .93, .8]); gl.uniform1ui(p.u.seed, n >>> 0); gl.uniform1f(p.u.grain, G.grain ?? .012); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.finish();
    const e = gl.getError(); if (e) throw new Error("gl " + e);
  }
}
export const sub = (a, b) => a.map((v, i) => v - b[i]), add = (a, b) => a.map((v, i) => v + b[i]), mul = (a, k) => a.map((v) => v * k), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], norm = (a) => { const l = Math.hypot(...a); return a.map((v) => v / l); };

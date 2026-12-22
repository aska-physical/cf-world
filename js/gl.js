/* Small WebGL2 renderer: instanced tubes and balls with a woven-carbon surface, a laminate disc, and cut concrete with carbon on it.
   No library. Each canvas gets its own context and draws only while it is on screen. */
(function () {
  'use strict';
  const LIGHT = `
  vec3 studio(vec3 d){
    /* two long softboxes and a cool floor bounce */
    float a=smoothstep(.10,.0,abs(d.y-.62))*smoothstep(.95,.2,abs(d.x+.15));
    float b=smoothstep(.07,.0,abs(d.x-.72))*smoothstep(.9,.1,abs(d.y+.05));
    float c=smoothstep(.16,.0,abs(d.x+.86))*smoothstep(.8,.0,abs(d.y));
    a*=smoothstep(-.25,.35,d.z);b*=smoothstep(-.2,.3,d.z);
    vec3 e=vec3(1.0,.985,.96)*a*1.9+vec3(.80,.88,1.0)*b*1.5+vec3(.16,.36,1.0)*c*.9;
    return e+vec3(.030,.034,.042)*(1.2+d.y);
  }
  vec3 tone(vec3 c){c=c*1.12;c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);return pow(clamp(c,0.,1.),vec3(1./2.2));}
  float hair(vec3 T,vec3 H,float n){float d=dot(T,H);return pow(max(1.-d*d,0.),n);}
  vec3 carbon(vec3 N,vec3 T,vec3 V,float amp){
    vec3 L1=normalize(vec3(-.35,.85,.55)),L2=normalize(vec3(.8,.15,.6)),L3=normalize(vec3(-.9,-.1,.35));
    float d1=max(dot(N,L1),0.),d2=max(dot(N,L2),0.),d3=max(dot(N,L3),0.);
    vec3 c=vec3(.010,.011,.013)+vec3(.020)*d1+vec3(.012)*d2;
    c+=vec3(.95,.97,1.)*hair(T,normalize(L1+V),70.)*d1*.42*amp;
    c+=vec3(.75,.85,1.)*hair(T,normalize(L2+V),50.)*d2*.26*amp;
    c+=vec3(.15,.38,1.)*hair(T,normalize(L3+V),24.)*d3*.22*amp;
    return c;
  }`;
  const TUBE_V = `#version 300 es
  precision highp float;
  layout(location=0) in vec3 g; layout(location=1) in vec4 iA; layout(location=2) in vec4 iB;
  uniform mat4 VP; uniform vec3 eye;
  out vec3 P,N,X,H; out vec2 uv; flat out float kind,rad;
  void main(){
    vec3 ax=iB.xyz-iA.xyz; float l=length(ax); ax/=max(l,1e-6);
    vec3 r=abs(ax.z)<.9?vec3(0,0,1):vec3(0,1,0); vec3 e1=normalize(cross(ax,r)),e2=cross(ax,e1);
    N=e1*g.x+e2*g.y; H=-e1*g.y+e2*g.x; X=ax; rad=iA.w; kind=iB.w;
    P=iA.xyz+ax*(g.z*l)+N*rad; uv=vec2(g.z*l,atan(g.y,g.x)); gl_Position=VP*vec4(P,1.);
  }`;
  const TUBE_F = `#version 300 es
  precision highp float;
  in vec3 P,N,X,H; in vec2 uv; flat in float kind,rad; uniform vec3 eye,bg; uniform vec4 fog; uniform float core; out vec4 o;
  ${LIGHT}
  void main(){
    vec3 V=normalize(eye-P),n=normalize(N),col; float ao=mix(.30,1.,smoothstep(0.,core,length(P.yz)));
    if(kind<1.5){
      float K=max(4.,2.*floor(rad*38.)), p=uv.y/6.2831853*K+uv.x*K/(6.2831853*rad), q=uv.y/6.2831853*K-uv.x*K/(6.2831853*rad);
      vec2 w=vec2(p,q), f=fract(w)-.5, c=floor(w); bool warp=mod(c.x-c.y,4.)<2.;
      vec3 t1=normalize(normalize(X)+normalize(H)),t2=normalize(normalize(X)-normalize(H));
      vec3 T=warp?t2:t1,S=warp?t1:t2; float s=warp?f.x:f.y,e=warp?f.y:f.x, fade=1.-smoothstep(.35,1.1,max(fwidth(p),fwidth(q)));
      n=normalize(n+S*s*.55*fade); T=normalize(T-N*e*.35*fade*1.0);
      float gap=mix(1.,smoothstep(.5,.40,abs(s)),fade*.75);
      vec3 A=carbon(n,T,V,1.),B=.5*(carbon(normalize(N),t1,V,1.)+carbon(normalize(N),t2,V,1.));
      col=mix(B,A,fade)*gap;
      vec3 m=normalize(N); float F=.04+.96*pow(1.-max(dot(m,V),0.),5.); col+=studio(reflect(-V,m))*F*.95;
    } else {
      vec3 L=normalize(vec3(-.35,.85,.55)); float d=max(dot(n,L),0.),h=pow(max(dot(n,normalize(L+V)),0.),40.);
      vec3 b=kind<2.5?vec3(.055,.20,.95):kind<3.5?vec3(1.,.13,.05):vec3(.30,.33,.38);
      col=b*(.30+.9*d)+vec3(.5,.6,.8)*h*.5; ao=mix(.6,1.,ao);
    }
    col*=ao; float z=length(eye-P); col=mix(col,bg,clamp((z-fog.x)/(fog.y-fog.x),0.,1.)*fog.z);
    o=vec4(tone(col),1.);
  }`;
  const BALL_V = `#version 300 es
  precision highp float;
  layout(location=0) in vec3 g; layout(location=1) in vec4 iA; uniform mat4 VP; uniform float scale; out vec3 P,N;
  void main(){N=g;P=iA.xyz+g*iA.w*scale;gl_Position=VP*vec4(P,1.);}`;
  const BALL_F = `#version 300 es
  precision highp float;
  in vec3 P,N; uniform vec3 eye,bg; uniform vec4 fog; uniform float core,ghost; out vec4 o;
  ${LIGHT}
  void main(){
    vec3 V=normalize(eye-P),n=normalize(N),L=normalize(vec3(-.35,.85,.55)); float d=max(dot(n,L),0.),f=pow(1.-max(dot(n,V),0.),3.);
    float ao=mix(.35,1.,smoothstep(0.,core,length(P.yz)));
    if(ghost>0.){ vec3 c=vec3(.030,.033,.040)*(.30+1.3*d)+vec3(.10,.26,1.)*f*.55+vec3(.85,.92,1.)*pow(max(dot(n,normalize(L+V)),0.),28.)*.30; o=vec4(tone(c),mix(.72,1.,f)*ghost); return; }
    vec3 r=studio(reflect(-V,n)); vec3 col=vec3(.16,.17,.19)*(.10+.75*d)+r*vec3(.62,.65,.70)*(.42+.5*f);
    col*=ao; float z=length(eye-P); col=mix(col,bg,clamp((z-fog.x)/(fog.y-fog.x),0.,1.)*fog.z); o=vec4(tone(col),1.);
  }`;
  const DISC_V = `#version 300 es
  precision highp float;
  layout(location=0) in vec3 g; uniform mat4 VP; uniform vec3 k; uniform float R,thick; out vec3 P,N; out vec2 q; flat out float side;
  void main(){ vec2 p=g.xy*R; q=g.xy; float w=.5*(k.x*p.x*p.x+k.y*p.y*p.y+k.z*p.x*p.y);
    vec3 n=normalize(vec3(-(k.x*p.x+.5*k.z*p.y),-(k.y*p.y+.5*k.z*p.x),1.));
    float mean=.125*(k.x+k.y)*R*R; P=vec3(p,w-mean)/R+n*thick*g.z; N=n; side=g.z; gl_Position=VP*vec4(P,1.); }`;
  const DISC_F = `#version 300 es
  precision highp float;
  in vec3 P,N; in vec2 q; flat in float side; uniform vec3 eye; uniform vec2 top,bot; uniform float edge; out vec4 o;
  ${LIGHT}
  float hash(float x){return fract(sin(x*127.1)*43758.5453);}
  float noise(float x){float i=floor(x),f=fract(x);return mix(hash(i),hash(i+1.),f*f*(3.-2.*f));}
  void main(){
    vec3 V=normalize(eye-P),n=normalize(N); bool up=dot(n,V)>0.; if(!up)n=-n; vec2 t=up?top:bot;
    vec3 T=normalize(vec3(t,0.)-n*dot(vec3(t,0.),n)); float x=dot(q,vec2(-t.y,t.x));
    float px=fwidth(x)*300.; float s=noise(x*300.)*(1.-smoothstep(.4,1.4,px))+noise(x*60.)*.8+noise(x*14.)*.5;
    vec3 S=cross(n,T); vec3 m=normalize(n+S*(s-1.1)*.16);
    vec3 col=carbon(m,T,V,.42)*(.25+.75*s); float F=.04+.96*pow(1.-max(dot(n,V),0.),5.); col+=studio(reflect(-V,n))*F*1.1;
    float r=length(q); col=mix(col,vec3(.10,.32,1.)*.9,edge*smoothstep(.985,.992,r));
    o=vec4(tone(col),1.);
  }`;

  /* Cut blocks and sheets: each part is the area between two lines, pushed through a depth. */
  const LOFT_V = `#version 300 es
  precision highp float;
  layout(location=0) in vec3 g; layout(location=1) in vec3 n; layout(location=2) in vec4 a; layout(location=3) in vec3 t;
  uniform mat4 VP; out vec3 P,N,X; out vec2 uv; flat out float kind; out float glow;
  void main(){P=g;N=n;X=t;uv=a.xy;kind=a.z;glow=a.w;gl_Position=VP*vec4(g,1.);}`;
  const LOFT_F = `#version 300 es
  precision highp float;
  in vec3 P,N,X; in vec2 uv; flat in float kind; in float glow; uniform vec3 eye; uniform float grain; out vec4 o;
  ${LIGHT}
  float h3(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
  float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
  float line(float x){float i=floor(x),f=fract(x);return mix(fract(sin(i*127.1)*43758.5453),fract(sin((i+1.)*127.1)*43758.5453),f*f*(3.-2.*f));}
  void main(){
    vec3 V=normalize(eye-P),n=normalize(N),L=normalize(vec3(-.45,.55,.75)),L2=normalize(vec3(.55,-.65,.5)); if(dot(n,V)<0.)n=-n;
    float d=max(dot(n,L),0.),e=max(dot(n,L2),0.); vec3 col;
    if(kind<.5){ /* concrete: stones on the cut face, fine grain elsewhere */
      vec3 q=P*grain; float m=n3(q*31.),k=n3(q*6.); vec3 b=vec3(.118,.122,.130)*(.72+.42*m+.30*k);
      if(abs(n.z)>.9){ /* cut stones: one irregular pebble per cell */
        for(int L0=0;L0<2;L0++){ float f=L0==0?7.5:15.; vec2 g=q.xy*f+float(L0)*3.7,c=floor(g); float best=9.,id=0.;
          for(int j=-1;j<2;j++)for(int i=-1;i<2;i++){ vec2 a=c+vec2(i,j); float r=h3(vec3(a,1.7)),w=h3(vec3(a,4.1)); vec2 e2=g-a-.5-.55*(vec2(r,w)-.5); float t=6.28*w; e2=mat2(cos(t),sin(t),-sin(t),cos(t))*e2; e2.x*=.72; float z=(length(e2)+.10*(n3(vec3(g*2.6,r*9.))-.5))/(.20+.28*r); if(z<best){best=z;id=r;} }
          float edge=fwidth(best)+.03; vec3 st=mix(vec3(.060,.066,.078),vec3(.215,.208,.198),fract(id*7.3))*(.82+.36*n3(q*44.)); b=mix(b,st,(1.-smoothstep(1.-edge,1.,best))*step(.18,fract(id*13.1))); }
      } else b*=.86+.5*smoothstep(.70,.40,n3(q*vec3(9.,9.,9.)+20.))*.3;
      col=b*(.16+1.05*d+.5*e)+vec3(.05,.12,.42)*e*.05;
    } else if(kind<1.5){ /* carbon, fibers along the strip */
      float x=uv.y*grain; float w=line(x*180.)*(1.-smoothstep(.4,1.4,fwidth(x)*180.))+line(x*42.)*.8+line(x*9.)*.5;
      vec3 T=normalize(X-n*dot(X,n)),S=cross(n,T); vec3 mm=normalize(n+S*(w-1.1)*.18);
      col=carbon(mm,T,V,.55)*(.3+.8*w); float F=.04+.96*pow(1.-max(dot(n,V),0.),5.); col+=studio(reflect(-V,n))*F*.8+vec3(.012,.013,.016);
    } else if(kind<2.5){ col=vec3(.030,.115,.80)*(.30+.62*d+.35*e)+vec3(.5,.65,.9)*pow(max(dot(n,normalize(L+V)),0.),60.)*.10; }
    else if(kind<3.5){ col=vec3(.30,.32,.35)*(.2+.8*d+.3*e)+studio(reflect(-V,n))*.5; }
    else { col=vec3(1.,.13,.05)*(.4+.8*d+.3*e); }
    col=mix(col,vec3(1.,.13,.05)*(.55+.6*d+.3*e),clamp(glow,0.,1.)*.82); col+=vec3(.05,.20,.95)*clamp(-glow,0.,1.)*.8;
    o=vec4(tone(col),1.);
  }`;

  const M4 = {
    mul(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; } return o; },
    persp(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2), o = new Float32Array(16); o[0] = t / asp; o[5] = t; o[10] = (f + n) / (n - f); o[11] = -1; o[14] = 2 * f * n / (n - f); return o; },
    look(e, c, up) { const z = CF.unit([e[0] - c[0], e[1] - c[1], e[2] - c[2]]), x = CF.unit(CF.cross(up, z)), y = CF.cross(z, x);
      return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -CF.dot(x, e), -CF.dot(y, e), -CF.dot(z, e), 1]); }
  };

  class Stage {
    constructor(canvas) {
      this.c = canvas;
      const gl = this.gl = canvas.getContext('webgl2', { antialias: true, alpha: false, powerPreference: 'high-performance' });
      if (!gl) throw new Error('WebGL2 is not available');
      this.progs = {}; this.bg = [0.006, 0.0066, 0.008]; this.seen = true; this.size();
      gl.enable(gl.DEPTH_TEST);
    }
    prog(name, v, f) {
      if (this.progs[name]) return this.progs[name];
      const gl = this.gl, p = gl.createProgram();
      for (const [t, src] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) {
        const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(name + ': ' + gl.getShaderInfoLog(s));
        gl.attachShader(p, s);
      }
      gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
      return this.progs[name] = { p, u };
    }
    size() {
      const d = Math.min(devicePixelRatio || 1, 2), w = Math.max(2, Math.round(this.c.clientWidth * d)), h = Math.max(2, Math.round(this.c.clientHeight * d));
      if (this.c.width !== w || this.c.height !== h) { this.c.width = w; this.c.height = h; }
      this.asp = w / h;
    }
    mesh(verts, idx, instanced) {
      const gl = this.gl, vao = gl.createVertexArray(); gl.bindVertexArray(vao);
      const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
      const e = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, e); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(idx), gl.STATIC_DRAW);
      const m = { vao, n: idx.length };
      if (instanced) {
        m.inst = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, m.inst);
        for (let i = 0; i < instanced; i++) { gl.enableVertexAttribArray(1 + i); gl.vertexAttribPointer(1 + i, 4, gl.FLOAT, false, instanced * 16, i * 16); gl.vertexAttribDivisor(1 + i, 1); }
      }
      gl.bindVertexArray(null); return m;
    }
    begin() { const gl = this.gl; this.size(); gl.viewport(0, 0, this.c.width, this.c.height);
      const g = v => { v *= 1.12; v = (v * (2.51 * v + .03)) / (v * (2.43 * v + .59) + .14); return Math.pow(v, 1 / 2.2); };
      gl.clearColor(g(this.bg[0]), g(this.bg[1]), g(this.bg[2]), 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); }
    camera(eye, at, fov, up, shift) { this.eye = eye; const p = M4.persp(fov, this.asp, .1, 400); if (shift) { p[8] = -shift[0]; p[9] = -shift[1]; } this.VP = M4.mul(p, M4.look(eye, at, up || [0, 1, 0])); }
    project(p) { const m = this.VP, w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15]; return [(m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12]) / w * .5 + .5, .5 - (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]) / w * .5]; }
  }

  /* ---------- a mast: tubes, joints, cables, optional packing balls ---------- */
  class Mast {
    constructor(stage, spec, opt = {}) {
      this.st = stage; this.m = spec; this.o = Object.assign({ r: 0.105, sides: 16, joint: 0.20, cable: 0.028 }, opt);
      const S = this.o.sides, v = [], ix = [];
      for (let i = 0; i <= S; i++) { const a = i / S * 2 * Math.PI, c = Math.cos(a), s = Math.sin(a); v.push(c, s, 0, c, s, 1); }
      for (let i = 0; i < S; i++) ix.push(2 * i, 2 * i + 2, 2 * i + 1, 2 * i + 1, 2 * i + 2, 2 * i + 3);
      this.tube = stage.mesh(v, ix, 2);
      const sphere = (A, B) => { const v = [], ix = [];
        for (let j = 0; j <= B; j++) for (let i = 0; i <= A; i++) { const p = j / B * Math.PI, t = i / A * 2 * Math.PI; v.push(Math.sin(p) * Math.cos(t), Math.cos(p), Math.sin(p) * Math.sin(t)); }
        for (let j = 0; j < B; j++) for (let i = 0; i < A; i++) { const a = j * (A + 1) + i; ix.push(a, a + 1, a + A + 1, a + 1, a + A + 2, a + A + 1); }
        return stage.mesh(v, ix, 1); };
      this.ball = sphere(16, 10); this.big = sphere(36, 22);
      this.pos = null; this.SEG = 6;
      const nc = spec.bars.filter(b => b[2] === 2).length;
      this.inst = new Float32Array(((spec.bars.length - nc) + nc * this.SEG) * 8); this.binst = new Float32Array(spec.cells.length * 24);
      this.set(0);
    }
    set(s, route) {
      if (s === this.s && route === this.route) return; this.s = s; this.route = route;
      const p = this.pos = CF.pose(this.m, s, this.pos, route), I = this.inst, o = this.o, open = 2 + Math.SQRT2; let q = 0, x0 = 1e9, x1 = -1e9, core = 0;
      for (const [i, j, k] of this.m.bars) {
        const a = 3 * i, b = 3 * j;
        if (k < 2) { const r = k ? o.r * 1.6818 : o.r; I[q++] = p[a]; I[q++] = p[a + 1]; I[q++] = p[a + 2]; I[q++] = r; I[q++] = p[b]; I[q++] = p[b + 1]; I[q++] = p[b + 2]; I[q++] = k; continue; }
        /* a cable shorter than its open length hangs in a bow; one longer than it is drawn red */
        const dx = p[b] - p[a], dy = p[b + 1] - p[a + 1], dz = p[b + 2] - p[a + 2], d = Math.hypot(dx, dy, dz), tight = d > open * 1.0005;
        const sag = tight ? 0 : Math.sqrt(Math.max(0, .375 * d * (open - d))) * .8;
        const my = p[a + 1] + p[b + 1], mz = p[a + 2] + p[b + 2], ml = Math.hypot(my, mz) || 1; let uy = my / ml, uz = mz / ml;
        const N = this.SEG, at = t => { const h = sag * 4 * t * (1 - t); return [p[a] + dx * t, p[a + 1] + dy * t + uy * h, p[a + 2] + dz * t + uz * h]; };
        let prev = at(0);
        for (let n = 1; n <= N; n++) { const c = at(n / N); I[q++] = prev[0]; I[q++] = prev[1]; I[q++] = prev[2]; I[q++] = o.cable * (tight ? 1.7 : 1); I[q++] = c[0]; I[q++] = c[1]; I[q++] = c[2]; I[q++] = tight ? 3 : 2; prev = c; }
      }
      this.n = q / 8;
      const J = this.binst; let r = 0;
      for (let i = 0; i < p.length; i += 3) { J[r++] = p[i]; J[r++] = p[i + 1]; J[r++] = p[i + 2]; J[r++] = o.joint; x0 = Math.min(x0, p[i]); x1 = Math.max(x1, p[i]); core = Math.max(core, Math.hypot(p[i + 1], p[i + 2])); }
      this.x0 = x0; this.x1 = x1; this.core = core; this.dirty = true;
    }
    draw(fog, ghost) {
      const g = this.st.gl, st = this.st;
      if (this.dirty) { g.bindBuffer(g.ARRAY_BUFFER, this.tube.inst); g.bufferData(g.ARRAY_BUFFER, this.inst, g.DYNAMIC_DRAW); for (const b of [this.ball, this.big]) { g.bindBuffer(g.ARRAY_BUFFER, b.inst); g.bufferData(g.ARRAY_BUFFER, this.binst, g.DYNAMIC_DRAW); } this.dirty = false; }
      let P = st.prog('tube', TUBE_V, TUBE_F); g.useProgram(P.p); const common = () => { g.uniformMatrix4fv(P.u.VP, false, st.VP); g.uniform3fv(P.u.eye, st.eye); g.uniform3fv(P.u.bg, st.bg); g.uniform4f(P.u.fog, fog[0], fog[1], fog[2], 0); g.uniform1f(P.u.core, this.core * .95); };
      common(); g.bindVertexArray(this.tube.vao); g.drawElementsInstanced(g.TRIANGLES, this.tube.n, g.UNSIGNED_SHORT, 0, this.n);
      P = st.prog('ball', BALL_V, BALL_F); g.useProgram(P.p); common(); g.uniform1f(P.u.scale, 1); g.uniform1f(P.u.ghost, 0); g.bindVertexArray(this.ball.vao);
      g.drawElementsInstanced(g.TRIANGLES, this.ball.n, g.UNSIGNED_SHORT, 0, this.pos.length / 3);
      if (ghost > 0.01) { /* depth first, then colour, so only the nearest ball shows */
        g.uniform1f(P.u.scale, Math.SQRT1_2 / this.o.joint); g.uniform1f(P.u.ghost, ghost); g.bindVertexArray(this.big.vao);
        const go = () => g.drawElementsInstanced(g.TRIANGLES, this.big.n, g.UNSIGNED_SHORT, 0, this.pos.length / 3);
        g.colorMask(false, false, false, false); go(); g.colorMask(true, true, true, true);
        g.enable(g.BLEND); g.blendFunc(g.SRC_ALPHA, g.ONE_MINUS_SRC_ALPHA); g.depthFunc(g.LEQUAL); go(); g.depthFunc(g.LESS); g.disable(g.BLEND);
      }
      g.bindVertexArray(null);
    }
  }

  /* ---------- a cured disc ---------- */
  class Disc {
    constructor(stage) {
      this.st = stage; const v = [], ix = [], A = 96, B = 36;
      for (const z of [.5, -.5]) for (let j = 0; j <= B; j++) for (let i = 0; i <= A; i++) { const r = j / B, t = i / A * 2 * Math.PI; v.push(r * Math.cos(t), r * Math.sin(t), z); }
      const W = (A + 1) * (B + 1);
      for (const o of [0, W]) for (let j = 0; j < B; j++) for (let i = 0; i < A; i++) { const a = o + j * (A + 1) + i; ix.push(a, a + 1, a + A + 1, a + 1, a + A + 2, a + A + 1); }
      for (let i = 0; i < A; i++) { const a = B * (A + 1) + i; ix.push(a, a + 1, a + W, a + 1, a + W + 1, a + W); }
      this.mesh = stage.mesh(v, ix, 0);
    }
    draw(k, R, thick, top, bot) {
      const g = this.st.gl, P = this.st.prog('disc', DISC_V, DISC_F), d = a => [Math.cos(a * Math.PI / 180), Math.sin(a * Math.PI / 180)];
      g.useProgram(P.p); g.uniformMatrix4fv(P.u.VP, false, this.st.VP); g.uniform3fv(P.u.eye, this.st.eye); g.uniform3f(P.u.k, k[0], k[1], k[2]); g.uniform1f(P.u.R, R); g.uniform1f(P.u.thick, thick);
      g.uniform2fv(P.u.top, d(top)); g.uniform2fv(P.u.bot, d(bot)); g.uniform1f(P.u.edge, 1); g.bindVertexArray(this.mesh.vao); g.drawElements(g.TRIANGLES, this.mesh.n, g.UNSIGNED_SHORT, 0); g.bindVertexArray(null);
    }
  }
  /* ---------- cut concrete, carbon sheets and fittings ---------- */
  const KIND = { concrete: 0, carbon: 1, blue: 2, steel: 3, red: 4 };
  class Loft {
    constructor(stage) {
      const g = stage.gl; this.st = stage; this.vao = g.createVertexArray(); this.buf = g.createBuffer(); this.n = 0; this.v = [];
      g.bindVertexArray(this.vao); g.bindBuffer(g.ARRAY_BUFFER, this.buf);
      [[3, 0], [3, 12], [4, 24], [3, 40]].forEach(([n, o], i) => { g.enableVertexAttribArray(i); g.vertexAttribPointer(i, n, g.FLOAT, false, 52, o); }); g.bindVertexArray(null);
    }
    clear() { this.v = []; return this; }
    /* A and B are lines of equal length in the x-y plane; the part fills the space between them from z0 to z1 */
    add(A, B, z0, z1, kind, glow) {
      const v = this.v, k = KIND[kind], gl = typeof glow === 'function' ? glow : () => glow || 0, n = A.length;
      const push = (p, z, nx, ny, nz, u, w, i, tx, ty) => v.push(p[0], p[1], z, nx, ny, nz, u, w, k, gl(i), tx, ty, 0);
      const wall = (P, flip) => {
        const s = [0], T = []; for (let i = 1; i < P.length; i++) { const dx = P[i][0] - P[i - 1][0], dy = P[i][1] - P[i - 1][1], l = Math.hypot(dx, dy) || 1e-9; s.push(s[i - 1] + l); T.push([dx / l, dy / l]); }
        /* smooth over gentle bends, keep a crease at sharp ones */
        const at = (i, j) => { const a = T[j], b = T[i === j ? j - 1 : j + 1]; if (!b || a[0] * b[0] + a[1] * b[1] < .86) return a; const x = a[0] + b[0], y = a[1] + b[1], l = Math.hypot(x, y); return [x / l, y / l]; };
        for (let j = 0; j < T.length; j++) { if (s[j + 1] - s[j] < 1e-7) continue; const a = at(j, j), b = at(j + 1, j), f = flip ? -1 : 1;
          const q = (i, t, z) => push(P[i], z, t[1] * f, -t[0] * f, 0, s[i], z, i, t[0], t[1]);
          q(j, a, z0); q(j + 1, b, z0); q(j + 1, b, z1); q(j, a, z0); q(j + 1, b, z1); q(j, a, z1); }
      };
      wall(A, false); wall(B, true);
      for (const i of [0, n - 1]) { const a = A[i], b = B[i], dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy); if (l < 1e-6) continue; const q = (p, z) => push(p, z, dy / l, -dx / l, 0, 0, z, i, dx / l, dy / l); q(a, z0); q(b, z0); q(b, z1); q(a, z0); q(b, z1); q(a, z1); }
      for (const [z, m] of [[z1, 1], [z0, -1]]) for (let i = 0; i < n - 1; i++) { const t = [A[i + 1][0] - A[i][0], A[i + 1][1] - A[i][1]], l = Math.hypot(...t) || 1, q = (p, j, w) => push(p, z, 0, 0, m, i, w, j, t[0] / l, t[1] / l); q(A[i], i, 0); q(A[i + 1], i + 1, 0); q(B[i + 1], i + 1, .02); q(A[i], i, 0); q(B[i + 1], i + 1, .02); q(B[i], i, .02); }
      return this;
    }
    /* a sheet of thickness t on the left-hand side of a line */
    sheet(P, t, z0, z1, kind, glow) { return this.add(P, offset(P, t), z0, z1, kind, glow); }
    disc(x, y, r, z0, z1, kind) { const A = [], B = [], n = 12; for (let i = 0; i <= n; i++) { const a = Math.PI * i / n; A.push([x - r * Math.cos(a), y + r * Math.sin(a)]); B.push([x - r * Math.cos(a), y - r * Math.sin(a)]); } return this.add(B, A, z0, z1, kind); }
    draw(grain) {
      const g = this.st.gl, P = this.st.prog('loft', LOFT_V, LOFT_F); g.bindVertexArray(this.vao);
      if (this.v.length) { g.bindBuffer(g.ARRAY_BUFFER, this.buf); g.bufferData(g.ARRAY_BUFFER, new Float32Array(this.v), g.DYNAMIC_DRAW); this.n = this.v.length / 13; this.v = []; }
      g.useProgram(P.p); g.uniformMatrix4fv(P.u.VP, false, this.st.VP); g.uniform3fv(P.u.eye, this.st.eye); g.uniform1f(P.u.grain, grain || 1); g.drawArrays(g.TRIANGLES, 0, this.n); g.bindVertexArray(null);
    }
  }
  /* parallel line at distance t to the left of the direction of travel */
  function offset(P, t) {
    return P.map((p, i) => { const a = P[Math.max(0, i - 1)], b = P[Math.min(P.length - 1, i + 1)], u = CF.unit([p[0] - a[0], p[1] - a[1], 0]), w = CF.unit([b[0] - p[0], b[1] - p[1], 0]);
      const U = i ? u : w, W = i < P.length - 1 ? w : u, x = U[0] + W[0], y = U[1] + W[1], l = Math.hypot(x, y) || 1, c = Math.max(.5, l / 2); return [p[0] - y / l * t / c, p[1] + x / l * t / c]; });
  }
  window.GLX = { Stage, Mast, Disc, Loft, offset };
})();

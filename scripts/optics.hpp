/* Optical passes for Aube. All drawing takes place before the display curve. */
struct Matte {
 int w=0,h=0;
 vector<unsigned char> data;
 void read(string file){
  ifstream f("build/H/"+file+".mask",ios::binary);
  if(!f) throw runtime_error("run scripts/lettering.py first");
  f.read((char*)&w,4);f.read((char*)&h,4);data.resize(w*h);f.read((char*)data.data(),data.size());
 }
 float sample(float x,float y)const{
  if(x<0||y<0||x>=w-1||y>=h-1)return 0;
  int i=int(y)*w+int(x);float u=fract(x),v=fract(y);
  return mix(mix(float(data[i]),float(data[i+1]),u),mix(float(data[i+w]),float(data[i+w+1]),u),v)/255;
 }
};
Matte nameplate,caption;
// Separable exponential approximation for the small optical point-spread core.
void spot(Buf&im,float x,float y,float a,float b,V color){
 if(a<.08f||b<.08f)return;
 int x0=max(0,int(x-2.8f*a)),y0=max(0,int(y-2.8f*b)),x1=min(W,int(x+2.8f*a+1)),y1=min(H,int(y+2.8f*b+1));
 for(int j=y0;j<y1;j++)for(int i=x0;i<x1;i++) im[j*W+i]+=color*gauss((i+.5f-x)/a,(j+.5f-y)/b);
}
void filament(Buf&im,Screen p,Screen q,float r,V light){
 float dx=q.x-p.x,dy=q.y-p.y;
 float length=sqrtf(dx*dx+dy*dy);
 int n=clamp(int(1.3f*length/max(.3f,r)),1,220);
 for(int j=0;j<n;j++){
  float u=(j+.5f)/n;
  float fall=1.36f-.72f*u;
  spot(im,p.x+dx*u,p.y+dy*u,r,r,light*(fall*min(1.f,(1.f+.51f*length/r)/n)));
 }
}
void loft(Buf&im){
 if(frame>130)return;
 Key old=at(frame-.38f);
 float strength=.74f*S(1,21,frame)*S(118,58,frame);
 // Embers rising inside the nave. The projected radius and shutter trail depend
 // on depth, so nearby motes sweep past the lens as the camera withdraws.
 for(int i=1;i<=2200;i++){
   float y=63.5f*rand01(i*121)+.2f;
   float t0=rand01(i*9233)*.65f+.2f;
   float z=fract(rand01(i*874)+.137f*clockS*t0)*9.6f;
   float x=X-.048f*y+(rand01(i*1791)-.5f)*8.98f+.22f*sinf(t0*clockS*2.23f+i);
   V pos={x,y,z}; if(y<middle.o.y+.65f)continue;
   Screen p=project(pos,middle);if(p.x<0||p.x>W||p.y<0||p.y>H)continue;
   Screen q=project(pos-V{0,0,.022f*t0},old); if(!q.w)continue;
   float focus=abs(p.w-56*pix)/(160*pix);
   float b=.0039f+.008f*rand01(i*251);float r=clamp(p.w*b,.61f*pix,4.f*pix)+.23f*focus;
   float gain=(.12f+2.97f*sq(rand01(i*251)))*(.038f+sq(sinf(t0*clockS*5.41f+i*2.f)));
   gain*=S(0,1.3f,z)*S(9.3f,4.7f,z)*strength*min(1.f,p.w/(63.f*pix))/(1+.94f*focus);
   V col=mix(sun,pearl,rand01(i*617)*.83f)*gain;
   filament(im,p,q,r,col);
   if(r>1)spot(im,p.x,p.y,3.8f*r,3.8f*r,col*.028f);
 }
}
void impact(Buf&im){
 if(hit<0||hit>62)return;
 Screen foot=project({6.6f,-1.59f,.04f},middle);
 float bang=expf(-hit*.53f);
 V core=mix(ice,pearl,.81f);
 spot(im,foot.x,foot.y,46*pix,6*pix,core*(bang*4.85f));
 spot(im,foot.x,foot.y,117*pix,26*pix,core*(bang*.58f));
 spot(im,foot.x,foot.y,470*pix,1.13f*pix,core*(bang*.87f));
 spot(im,foot.x,foot.y,342*pix,3.25f*pix,ice*(bang*.095f));
 // Travel on the actual contact arris, from the water to the capital.
 float lead=min(30.29f,.95f+2.03f*hit);
 for(int i=0;i<240;i++){
  float z=30.29f*(i+.5f)/240;
  float x=6.57f-.4272f*z;
  Screen p=project({x,-1.53f,z},middle);
  float heat=(.056f+.94f*bell((z-lead)/3.3f)+.28f*S(lead+1,lead-1,z)*expf(-abs(lead-z)*.11f))*S(26,14,hit);
  spot(im,p.x,p.y,1.31f*pix,1.31f*pix,core*(3.25f*heat));
  spot(im,p.x,p.y,8.5f*pix,8.5f*pix,ice*(.026f*heat));
 }
 Screen p=project({6.57f-.4272f*lead,-1.54f,lead},middle);
 float a=S(0,2,hit)*S(23,14,hit);
 spot(im,p.x,p.y,8.3f*pix,7.1f*pix,pearl*(1.94f*a));
 spot(im,p.x,p.y,29*pix,29*pix,ice*(.53f*a));
 spot(im,p.x,p.y,120*pix,1.3f*pix,pearl*(.84f*a));
 // Two low lateral fans of spray. The tail follows the trajectory of each
 // droplet instead of a screen-space blur. Their reflections scatter in the lake.
 for(int i=1;i<=2200;i++){
  float birth=4.8f*sq(rand01(i*121)), t=hit-birth;
  if(t<0)continue;
  float speed=(.11f+1.02f*rand01(i*931))*((i%3)?.78f:1.55f);
  float side=i%2==0?1.f:-1.f;
  float angle=rand01(i*612)*2.5f-1.25f;
  float vz=(.056f+.246f*rand01(i*19))*(i%7==0?1.7f:1.f);
  float start=8.32f+side*(1.9f+rand01(i*2812)*1.32f);
  auto path=[&](float age){
   float r=speed*(1-expf(-age*.019f))/.019f;
   return V{start+side*r*cosf(angle),-1.7f-r*abs(sinf(angle)),.035f+age*vz-.016f*age*age};
  };
  V pos=path(t);if(pos.z<0)continue;
  Screen f=project(pos,middle),q=project(path(max(t-.4f,0.f)),middle);
  float rad=(.30f+.85f*sq(rand01(i*47)))*pix;
  float gain=(.104f+.98f*sq(rand01(i*1218)))*expf(-t*.093f);
  V c=mix(ice,gold,rand01(i*11))*gain;
  filament(im,f,q,max(.53f,rad),c);
  if(i%4==0) spot(im,f.x,f.y,2.4f*pix,2.4f*pix,c*.056f);
  f=project({pos.x,pos.y,-pos.z},middle);
  spot(im,f.x,f.y,2.1f*pix,.75f*pix,c*(.18f*noise(pos.x,pos.z*5)));
 }
}
// Repeated 2x reduction/low-pass and bilinear reconstruction are a smooth
// optical halo with a long faint tail, at negligible cost compared with rays.
void halation(Buf&im){
 int w=W,h=H;
 Buf work(im.size());
 #pragma omp parallel for schedule(static)
 for(int i=0;i<int(im.size());i++){
  V c=im[i];float l=max(c.x,max(c.y,c.z));
  work[i]=c*(S(.29f,1.19f,l)*min(1.f,4.4f/(l+.0001f)));
 }
 for(int level=0;level<8;level++){
  int u=w/2,v=h/2;if(u<=1||v<=1)break;
  Buf low(u*v);
  #pragma omp parallel for schedule(static)
  for(int j=0;j<v;j++)for(int i=0;i<u;i++){
   int k=2*j*w+2*i;
   low[j*u+i]=(work[k]+work[k+1]+work[k+w]+work[k+w+1])*.25f;
  }
  work.swap(low);w=u;h=v;
  if(level==0)continue;
  float gain[]={0,.068f,.063f,.051f,.047f,.052f,.043f,.03f};
  #pragma omp parallel for schedule(static)
  for(int j=0;j<H;j++){
   float sy=clamp((j+.5f)*h/H-.5f,0.f,h-1.0009766f);int a=sy;float ty=sy-a;
   for(int i=0;i<W;i++){
    float sx=clamp((i+.5f)*w/W-.5f,0.f,w-1.0009766f);int b=sx,k=a*w+b;float tx=sx-b;
    V g=mix(mix(work[k],work[k+1],tx),mix(work[k+w],work[k+w+1],tx),ty);
    im[j*W+i]+=g*gain[level];
   }
  }
 }
}
void light(Buf&im){
 Screen p=project({X-.048f*68,68,4.3f},middle);
 float flash=S(1,16,frame)*(.25f+.54f*bell((frame-28)/15.f)+.31f*bell((frame-56)/19.f));
 float width=p.w*2.5f;
 spot(im,p.x,p.y,width*2.4f,width*2.4f,sun*(.074f*flash));
 spot(im,p.x,p.y,width*1.17f,width*1.17f,gold*(.176f*flash));
 spot(im,p.x,p.y,width*2.53f,max(1.4f*pix,width*.027f),gold*(.18f*flash));
 spot(im,p.x,p.y,width*3.28f,max(.83f*pix,width*.0038f),gold*(.38f*flash));
 // A wide shaft of light emerging through the nave, fainter over the water.
 float breath=S(1,27,frame)*S(118,42,frame);
 if(breath>0){
  #pragma omp parallel for schedule(static)
  for(int j=0;j<H;j++)for(int i=0;i<W;i++){
   float x=(i+.5f-p.x)/(W*.40f),y=(j+.5f-p.y)/(H*.58f);
   float a=atan2f(y*H,x*W);
   float dust=fbm(cosf(a)*10+.31f*clockS,sinf(a)*10+.37f*clockS,4);
   float depth=expf(-2.51f*sqrtf(x*x+y*y));
   float shafts=depth*sq(dust+.12f)*breath*(.24f+.76f*S(.18f,-.21f,y));
   im[j*W+i]+=gold*(shafts*.36f);
  }
 }
}
void titles(Buf&im){
 if(frame<156)return;
 float entrance=S(156,175,frame);
 // Negative fill under the title. Reflections remain visible between the letters.
 #pragma omp parallel for schedule(static)
 for(int j=int(.545f*H);j<H;j++)for(int i=0;i<W;i++){
  float x=(i+.5f)/pix,y=(j+.5f)/pix;
  float fill=S(637,782,y)*bell((x-960)/565)*entrance;
  V &c=im[j*W+i];
  c*=1-.88f*fill;
 }
 for(int pass=0;pass<2;pass++){
  const Matte &g=pass?caption:nameplate;
  float t=pass?S(167,188,frame):entrance;
  if(t<.001f)continue;
  float cy=pass?909.f:780.f;
  float y0=cy+(pass?12.f:20.f)*(1-t);
  float size=1.f+.019f*(1.f-t);
  #pragma omp parallel for schedule(static)
  for(int j=max(0,int((y0-g.h*.27f)*pix));j<min(H,int((y0+g.h*.27f)*pix+2));j++){
   for(int i=int(546*pix);i<int(1374*pix);i++){
    float x=(i+.5f)/pix-960, y=(j+.5f)/pix-y0;
    float u=2*x/size+g.w*.5f-.5f,v=2*y/size+g.h*.5f-.5f;
    float edge=S(-.2f,.96f,t*(1.18f)-.15f*(u/g.w));
    float alpha=g.sample(u,v)*edge*t;
    if(alpha<.001f) continue;
    float sweep=bell((x+420.f-(frame-164.f)*20.3f+y*.82f)/76.f);
    float relief=g.sample(u,v+1.9f)-g.sample(u,v-1.9f);
    V ink=pass?V{.642f,.72f,.955f}:mix(V{.74f,.79f,.91f},V{1.37f,1.24f,1.05f},S(48,-45,y));
    ink*=1+.18f*relief+.39f*sweep;
    im[j*W+i]=mix(im[j*W+i],ink,alpha);
   }
  }
 }
}
void effects(Buf&im){
 loft(im);light(im);impact(im);halation(im);titles(im);
}

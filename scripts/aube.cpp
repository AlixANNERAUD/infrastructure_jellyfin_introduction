/*
   La Voûte de l'aube • renderer for the Blender stage, little-endian CPU.
   The negative is linear RGB. One full-frame lens, no edits. Ray/triangle
   intersections are performed by Embree, including the reflection in the water.
*/
#include <embree4/rtcore.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <random>
#include <string>
#include <vector>
#include <stdexcept>
#include <omp.h>
using namespace std;
constexpr float PI=3.14159265359f, X=-11.79f, HIT=145.f;
struct V{
 float x,y,z;
 V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
 V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
 V operator-()const{return {-x,-y,-z};}
 V operator*(V b)const{return {x*b.x,y*b.y,z*b.z};}
 V operator*(float f)const{return {x*f,y*f,z*f};}
 V operator/(float f)const{return *this*(1.f/f);}
 V& operator+=(V b){return *this=*this+b;}
 V& operator*=(float f){return *this=*this*f;}
};
V operator*(float f,V v){return v*f;}
float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
float len(V a){return sqrtf(dot(a,a));}
V unit(V a){return a* (1.f/sqrtf(max(1.e-16f,dot(a,a))));}
float sat(float x){return min(1.f,max(x,0.f));}
float sq(float x){return x*x;}
float bell(float x){return expf(-x*x);}
float gauss(float x,float y){return expf(-x*x-y*y);}
float ease(float x){x=sat(x);return x*x*(3-2*x);}
float S(float a,float b,float x){return ease((x-a)/(b-a));}
float fract(float x){return x-floorf(x);}
template <class T> T mix(T a,T b,float t){return a+(b-a)*t;}
const V gold={1,.465f,.149f},sun={1,.287f,.051f},ice={.415f,.615f,1},pearl={1,.83f,.65f},silver={.811f,.86f,1},night={.041f,.062f,.165f};
uint32_t scramble(uint32_t x){
 x ^= x >> 16; x*=0x7feb352dU; x^=x>>15; x*=0x846ca68bU; return x^(x>>16);
}
float rand01(uint32_t x){return (scramble(x)>>8)*(1.f/16777216.f);}
float lattice(int x,int y){return rand01(x*0x8da6b343U+y*0xd8163841U);}
float noise(float x,float y){
 int i=floorf(x),j=floorf(y);float a=ease(x-i),b=ease(y-j);
 return mix(mix(lattice(i,j),lattice(i+1,j),a),mix(lattice(i,j+1),lattice(i+1,j+1),a),b);
}
float fbm(float x,float y,int depth=5){
 float r=0,a=.5f;
 for(int k=0;k<depth;k++){
   r+=a*noise(x,y);
   float b=1.664f*x+1.184f*y+19.3f; y=1.664f*y-1.184f*x-3.1f; x=b; a*=.514f;
 }
 return r;
}
template<class T>vector<T> load(const string&name){
 ifstream s(name,ios::binary|ios::ate);if(!s)throw runtime_error(name+" is missing");
 size_t n=s.tellg();if(n%sizeof(T))throw runtime_error("truncated file: "+name);
 vector<T> data(n/sizeof(T)); s.seekg(0);s.read((char*)data.data(),n);
 return data;
}
struct Key {
 V o,rt,up,fw;float lens,shift;V move,ex,ey,ez;
 V inv(V v)const{return {dot(v,ex),dot(v,ey),dot(v,ez)};}
 V rot(V v)const{return v.x*ex+v.y*ey+v.z*ez;}
};
static_assert(sizeof(Key)==26*4);
struct Triangle {V p[3]; int material,moving;};
static_assert(sizeof(Triangle)==44);
vector<Key> keys;
Key at(float time){
 float f=clamp(4*(time-1),0.f,float(keys.size()-2));int k=int(f);
 auto &a=keys[k],&b=keys[k+1];float t=f-k;
 return {mix(a.o,b.o,t),mix(a.rt,b.rt,t),mix(a.up,b.up,t),mix(a.fw,b.fw,t),mix(a.lens,b.lens,t),mix(a.shift,b.shift,t),
   mix(a.move,b.move,t),mix(a.ex,b.ex,t),mix(a.ey,b.ey,t),mix(a.ez,b.ez,t)};
}
struct Model {
 RTCScene scene;
 vector<int> materials;
 void build(RTCDevice device,const vector<Triangle>& tris,int moving){
  scene=rtcNewScene(device);RTCGeometry g=rtcNewGeometry(device,RTC_GEOMETRY_TYPE_TRIANGLE);
  int count=0;for(auto &tri:tris)if(tri.moving==moving)count++;
  V *pos=(V*)rtcSetNewGeometryBuffer(g,RTC_BUFFER_TYPE_VERTEX,0,RTC_FORMAT_FLOAT3,12,count*3);
  auto *ix=(unsigned*)rtcSetNewGeometryBuffer(g,RTC_BUFFER_TYPE_INDEX,0,RTC_FORMAT_UINT3,12,count);
  int n=0;
  for(auto &tri:tris)if(tri.moving==moving){
   materials.push_back(tri.material);
   for(auto p:tri.p){pos[n]=p;ix[n]=n;n++;}
  }
  rtcCommitGeometry(g);rtcAttachGeometry(scene,g);rtcReleaseGeometry(g);rtcCommitScene(scene);
 }
 inline bool cast(V o,V d,float &dist,int&m,V&normal)const{
  RTCRayHit h;h.ray={o.x,o.y,o.z,.0003f,d.x,d.y,d.z,0,dist,~0u,0,0}; h.hit.geomID=RTC_INVALID_GEOMETRY_ID;
  rtcIntersect1(scene,&h);if(h.hit.geomID==RTC_INVALID_GEOMETRY_ID)return false;
  dist=h.ray.tfar;m=materials[h.hit.primID];normal=unit({h.hit.Ng_x,h.hit.Ng_y,h.hit.Ng_z});return true;
 }
};
Model nave,cle;
int W=960,H=540,samples=2;
float pix,frame,clockS,hit,open,halo,dawn;
Key middle;
struct Screen{float x,y,w;};
Screen project(V pos,const Key&cam){
 V v=pos-cam.o;float z=dot(cam.fw,v);float scale=cam.lens*W/(36*max(.01f,z));
 return {W*.5f+scale*dot(cam.rt,v),H*.5f+cam.shift*W-scale*dot(cam.up,v),z>0?scale:0};
}
// Night light, a layered atmosphere and the first thin glow over the sea.
V heavens(V d,bool reflected){
 float dx=d.x, h=max(0.f,d.z);
 float q=dx*3.6f+1.13f-.021f*clockS,r=h*6.4f+1.48f;
 float veil=fbm(q,r,4);
 float cloud=fbm(q*2.35f+veil*2.01f, r*2.15f+veil*2.86f,reflected?3:6);
 float drift=bell((h-.206f+.164f*dx+.235f*(veil-.5f))/.112f);
 float glow=bell((dx+.079f)/.272f);
 V c=V{.0018f,.0036f,.0115f}+V{.012f,.02f,.054f}*expf(-4.4f*h);
 c+=V{.11f,.175f,.375f}*((.16f+.84f*drift)*(.10f+glow)*sq(cloud));
 c+=V{.14f,.22f,.47f}*(drift*sq(max(0.f,cloud-.53f))*2.1f);
 c+=V{.085f,.146f,.32f}*(expf(-h*12)*(.37f+.82f*glow)*(.52f+.83f*cloud));
 float stripe=fbm(dx*6.25f+1.89f+clockS*.022f,h*69+3*veil,4);
 V hCol=mix(V{.13f,.181f,.36f},V{.64f,.274f,.128f},.6f*dawn);
 c+=hCol*(expf(-h*34)*(.34f+.72f*glow)*(.21f+1.47f*stripe));
 c+=V{.78f,.36f,.118f}*(dawn*expf(-h*71)*(.3f+.56f*glow)*(.28f+.94f*stripe));
 c*=.64f+.65f*S(.28f,.73f,cloud);
 c*=.79f+.21f*S(.12f,.62f,stripe);
 // Minute stars, locked to direction rather than to the screen.
 if(!reflected&&h>.031f){
  for(int j=0;j<2;j++){
   float sc=j==0?106.f:256.f, u=sc*dx+12.44f,v=sc*h+8.23f;
   int ax=floorf(u),ay=floorf(v); float a=lattice(ax,ay);
   if(a<.069f+.053f*drift){
    float px=fract(u)-.16f-.68f*lattice(ax+4,ay-212), py=fract(v)-.16f-.68f*lattice(ax+202,ay+2);
    float rad=(.032f+.018f*lattice(ax+84,ay))*(j?1.59f:1.f);
    float n=(px*px+py*py)/(rad*rad);
    float gain=(.019f+.77f*expf(-a*62))*(j?.53f:1.f)*(.92f+.08f*sinf(frame*.063f+ax+ay));
    c+=mix(ice,pearl,lattice(ax-22,ay-53))*(gain*(expf(-n)+.035f*expf(-n*.047f))*S(.035f,.12f,h));
   }
  }
 }
 c*=.59f+.16f*drift;
 V bank=mix(V{.032f,.054f,.123f},V{.164f,.122f,.142f},dawn)*(.58f+.62f*glow);
 c=mix(c,bank,expf(-h*68.f));
 return c*(.61f+.33f*open+.09f*halo);
}
V furnace(V p){
 // A living annulus cut out of the bronze astrolabe. Its centre kindles.
 float x=p.x-X+.048f*p.y,z=p.z-4.3f,d=sqrtf(x*x+z*z),a=atan2f(z,x);
 float n=fbm(3.1f*x+clockS*.32f,3.1f*z-clockS*.53f);
 float m=fbm(9*x+2.7f*n,9*z-2.6f*clockS,4);
 float r=.973f+open*.19f+(n-.47f)*.099f+(m-.5f)*.074f;
 float t=d-r;
 float light=S(1,21,frame);
 float plasma=fbm(24*cosf(a),24*sinf(a)-clockS*1.76f,4);
 float body=bell(t/(.045f+.09f*plasma))*(2.5f+6*m);
 float crown=expf(-fabsf(t)*(5.6f-4.2f*plasma))*sq(m+.14f)*2.12f;
 float inner=S(.04f,-.21f,t)*(.001f+1.8f*S(15,38,frame))*(.41f+n*1.04f+m*.41f);
 float rays=max(0.f,plasma-.31f)*sq(m+.15f)*expf(-1.5f*abs(t))*.65f;
 crown+=rays;
 float rim=.019f*bell((d-1.95f)/1.52f);
 return sun*(.0008f+light*(crown+rim+inner*.6f))+mix(sun,pearl,.36f)*(light*(body+inner));
}
V hall(V p,V n,V d,int m){
 float x=p.x-X+.048f*p.y,y=p.y,z=p.z-4.3f;
 float rr=sqrtf(x*x+z*z);
 if(y>67.91f)return furnace(p);
 float lit=.045f+.955f*S(1,22,frame);
 float stripe=sq(cosf((y-.7f)*PI/6.8f));
 float rough=.64f+.78f*fbm(p.x+1.36f*z,p.y+z*.84f,4)+.09f*noise(45*x,45*y+40*z);
 float v=abs(dot(n,d)), edge=sq(1-v);
 float key=max(0.f,dot(n,unit(V{X-3.1f,64,4.3f}-p)));
 float soft=max(0.f,dot(n,unit(V{X,0,2}-p)));
 float warm=.10f+.85f*bell((64-y)/11)+.145f*expf(-abs(y)/20);
 float cool=.021f+.36f*expf(-abs(y)/8);
 float inner=abs(n.x*x+n.z*z)/(rr+.5f);
 float s=powf(sat(dot(n,unit(V{X-3.1f,64,4.3f}-p-d*len(V{X-3.1f,64,4.3f}-p)))),14.f);
 float polish=(.05f+1.79f*edge+.58f*key+.52f*soft+.45f*inner)*(1.f+.29f*stripe);
 V c;
 if(m==9){
   float signal=S(48-1.48f*y,59-1.48f*y,frame);
   c=gold*(.015f+signal*(1.15f+.25f*sin(y)+1.4f*bell((65-y)/5)));
 }else if(m==3||m==7){
   c=V{1,.51f,.183f}*(.046f+warm*(polish+3.1f*s))*(m==3?1.17f:.41f)*rough;
   c+=V{.292f,.327f,.48f}*(cool*(.05f+polish))*(m==3?1.f:.46f);
 }else{
   float spec=(m==8?.36f:m==11?.058f:m==12?.21f:.133f);
   c=spec*rough*(gold*((.17f+key*1.97f+inner*.73f+edge*.69f)*warm+.045f)+
     ice*(cool*(.12f+soft*.83f+edge*.29f)));
 }
 float bounce=expf(-.44f*abs(p.z-1.8f)-.86f*abs(abs(x)-5.f))*(.55f+stripe);
 c+=sun*(bounce*.125f);
 float level=.26f+.21f*edge+.24f*key+.22f*bell((y-53)*.09f);
 if (m==9)level=.83f;
 if (y>63.5f&&rr<4.4f){
  float angle=atan2f(z,x);
  float sweep=sin(angle+clockS*1.33f-.29f*rr);
  level=(.038f+.46f*bell((rr-1.6f)*1.3f)+.22f*sq(cosf(angle-.65f))+1.65f*bell(10*sweep)+.35f*edge)*S(3,19,frame);
 }
 if(y<3) level*=.45f;
 c*=level;
 c+=gold*(.18f*bell((abs(x)-5.8f)/1.16f)*expf(-.58f*p.z)*lit);
 return c*lit;
}
// The studio lights are resolved on the brushed surface, not on the screen.
// Texture coordinates always stay with the descending piece.
V metal(V p,V local,V n,V d,int m,bool last){
 float x=local.x,z=local.z;
 float key=dot(n,unit({-.45f,-.65f,.78f}));
 float face=max(0.f,-n.y),glance=1-sat(-dot(n,d));
 V lref=d-2*dot(n,d)*n;
 float sheen=.3f+S(56,112,frame)*.7f;
 float drift=14*S(62,133,frame)+9*S(146,228,frame);
 float vein=fbm(x*.224f+56,z*.393f,5);
 float patina=fbm(x*.76f+1.75f*vein,z*.69f+1.4f*vein,4);
 float hair=noise(x*1.34f+z*.07f,z*23.4f+11*vein);
 float pat=.34f+.54f*vein+.48f*patina+.19f*hair;
 float pores=noise(x*22.08f,z*24.01f);
 float wear=fbm(4.5f*x+vein+.738f*z, 4.f*z+1.04f*patina,3);
 pat*=.83f+.32f*wear+.09f*pores;
 float groove=expf(-abs(vein*.71f+patina*.29f-.475f)*125.f);
 pat*=1-.15f*groove;
 float edgeTone=bell((x+.93f*z-11.f+drift*.42f+patina)/2.9f);
 float shine=bell((x+.47f*z+18.f-.94f*drift+.4f*wear)*1.81f);
 float stripe=.11f+.83f*max(0.f,key)+.50f*max(0.f,n.z)+.49f*edgeTone;
 float hot=max(0.f,lref.z+.38f*lref.x);
 float sweep=x+.86f*z+5*vein+1.1f*hair-drift;
 float band=bell((sweep+11)/6.7f)+.91f*bell((sweep-14)/6.15f)+.25f*bell((sweep-34)/2);
 float b=bell((x+.48f*z+1.8f*vein-13.4f+drift*.51f)/1.36f);
 float reflected=bell((lref.z-.32f+lref.x*.53f)*4.5f)+.86f*bell((lref.x+.77f)*8)+.4f*bell((lref.z+.5f)*12);
 float tr=frame-HIT;
 float path=abs(x-.003f)+abs(z-15.7f)*.83f;
 float pulse=S(-.25f,1.1f,tr)*bell((path-1.2f-tr*1.37f)/4.3f);
 float entrance=S(47,102,frame);
 float wake=.04f+.92f*S(-.3f,23.f,tr);
 float glint=bell((x+.59f*z+16.7f-.927f*tr)/3.2f)*S(3,10,tr)*S(64,43,tr);
 float edge=expf(-abs(p.z)*.35f);
 float along=bell((p.x+.425f*p.z-5.73f)/2.54f)*S(-3,4,p.z)*S(35,29,p.z);
 float hitLine=along*(.37f*bell(tr/4.7f)+1.6f*S(-.2f,.75f,tr)*bell((p.z-1.0f-1.74f*tr)/4.8f));
 V col;
 if(m==0||m==1){
   float base=.043f+.056f*face+.038f*max(0.f,key)+.68f*band+.16f*b+.02f*reflected;
   base*=.59f+.41f*face+.18f*edgeTone;
   base+=.43f*bell((x+.55f*z-28.5f+drift*.65f+vein)/1.55f);
   base+=.12f*shine;
   base*=sheen*pat*(.72f+wake*.28f);
   float gradient=.72f+.47f*S(18,33,z)-.48f*edge;
   V tint= m==0 ? V{.82f,.855f,.935f}:V{.132f,.237f,.905f};
   col=tint*(gradient*base*face);
   col+=ice*(.013f+.035f*reflected+.062f*glance);
   col+=pearl*(.22f*glint+.165f*pulse);
   col+=gold*(.113f*bell((x+12)/8)*bell((z-9)/7));
   col+=pearl*(.008f*pores+.034f*wear*band);
   if(!last) col*=1-.38f*along*S(136,145,frame);
 }else if(m==4){
   col=mix(ice,pearl,last?.33f:.74f)*(.07f+.22f*wake+8.8f*pulse+3.5f*glint+.41f*band+1.08f*edgeTone);
 }else{
   float edgeLight=(.031f+.056f*face+.09f*glance+.092f*band+reflected*(.14f+1.1f*glance))*
      (.27f+.78f*entrance)*pat*stripe;
   col=(m==2?(last?V{.305f,.47f,1}:silver):(m==3?gold:night*.77f))*edgeLight;
   col+=mix(ice,pearl,.63f)*(pulse*.89f+glint*1.06f+shine*.34f);
   if(m==2) col+=mix(ice,pearl,.23f)*((.078f+1.39f*sq(hot)+.61f*edgeTone+.88f*shine)*(.12f+.5f*band+.09f*reflected)*pat);
   if(m==3) col+=gold*(.12f+.81f*sq(hot)+.46f*band)*pat;
 }
 col+=mix(ice,pearl,.63f)*(hitLine*(.65f+glance));
 col+=gold*(.043f*edge*dawn);
 col*=.36f+.64f*S(-.3f,1.42f,p.z);
 col+=ice*(.085f*glance*glance);
 if(last) {
  float rim=S(12,21,x)*(.82f+.18f*bell((z-25)/6));
  col+=V{.183f,.331f,.92f}*(rim*(.034f+.071f*S(16,33,z)+.041f*patina+.075f*bell((z-25-.14f*(frame-145))/5.4f)));
  if(m==2) col+=ice*(.21f*rim*(.45f+.55f*pat));
 }
 return col*(.44f+.56f*entrance);
}
V air(V p,V c,float distance,bool reflected){
 float fog=S(35,210,distance)*.027f;
 float layer=S(-.3f,4.f,p.z);float bank=fbm(p.x*.095f+clockS*.021f,p.z*.36f,3);
 V out=c*(1-.91f*fog)+ice*(.14f*fog);
 out+=mix(ice,gold,dawn*.54f)*((1-layer)*(.009f+.029f*bank)*open);
 if(p.y>0){
   float vapour=min(.23f,max(0.f,p.y)*.0037f);
   out+=gold*vapour*(.009f+.054f*bell((p.x-X+.048f*p.y)*.48f))*S(1,28,frame);
 }
 return out;
}
V trace(const Key&k,V o,V d,float maxDist,bool mirrored){
 V n{},mn{};int m=-1,mm=-1;
 float dist=maxDist;
 if(o.y<69&&d.y>.025f){
  float t=(-.22f-o.y)/d.y, px=o.x+t*d.x,pz=o.z+t*d.z;
  if(o.y>-.22f||(t<=dist&&px>-30.f&&px<12.f&&pz>-1&&pz<34.5f))
    nave.cast(o,d,dist,m,n);
 }
 bool moved=false;
 V origin=k.inv(o-k.move),rd=k.inv(d);
 if(frame>=82&&rd.y>.01f){
  float t=(-1.61f-origin.y)/rd.y;float x=origin.x+t*rd.x,z=origin.z+t*rd.z;
  if((t<=dist&&x>-14&&x<33&&z>-3&&z<36)||origin.y>-1.61f)
   if(cle.cast(origin,rd,dist,mm,mn)){n=k.rot(mn);m=mm;moved=true;}
 }
 if(m<0)return {-1,0,0};
 V p=o+d*dist;
 if(dot(n,d)>0)n=-n;
 V col;
 if(m<=5)col=metal(p,moved?origin+rd*dist:p,n,d,m,moved);
 else col=hall(p,n,d,m);
 return air(p,col,dist,mirrored);
}
V lake(const Key &k,V p,V d,float dist){
 float x=p.x,y=p.y,t=clockS;
 // Crossed capillary waves, stretched by the low angle of the camera.
 float r=sqrtf(sq(x-6.64f)+sq(y+1.4f));
 float e=r-1.f-hit*1.29f;
 float wave=S(0,2,hit)*S(4,0,e)*S(-13,-3,e)*expf(-hit*.028f);
 float slope=wave*sinf(1.82f*e);
 float a0=noise(.254f*x+.036f*y,.706f*y+t*.51f);
 float a1=noise(.65f*x-.094f*y,2.1f*y-t*1.16f);
 float a2=noise(x*1.02f-y*.46f,y*6.71f+t*2.1f);
 float a3=noise(x*2.38f+y*.19f,y*19.4f-.31f*t);
 float h0=(a0-.5f)*.026f+(a1-.5f)*.023f+(a2-.5f)*.012f+(a3-.5f)*.005f;
 float h1=(noise(.65f*x+5,y*.7f-t*.324f)-.5f)*.038f;
 float w=(.70f+.81f*S(1,74,dist))*(1-.89f*S(180,580,dist));
 V n=unit({w*h1+slope*(x-6.64f)/max(.1f,r)*.03f,w*h0+slope*(y+1.4f)/max(.1f,r)*.041f,1});
 V ref=d-(2*dot(d,n))*n;
 ref.z=abs(ref.z);
 V c=trace(k,p+V{0,0,.002f},ref,2000,true);
 if(c.x<0)c=heavens(ref,true);
 float gloss=.093f+.46f*powf(sat(1.f-abs(d.z)),3);
 float gleam=.13f*expf(-sq(e)/2.5f)*S(-.2f,2,hit)*expf(-max(hit,0.f)*.043f);
 float fade=1.f-.32f*S(145,172,frame);
 float speck=1+1.1f*(a3-.5f);
 V flicker=gold*(.48f*gleam*speck)+pearl*(wave*.09f*sq(a1));
 V glow=gold*(.65f*S(1,18,frame)*bell((x-X+.048f*y)/(.34f+dist*.019f))*bell((y-39)/22)*sq(a1+a3*.35f));
 float light=.79f*bell((x-6.7f)/3.5f)*bell((y+5)/11)*bell(hit/3.6f);
 float contact=bell(y/10.5f)*S(-33,-21,x)*S(22,6,x);
 float shadow=(1-.81f*contact);
 float rough=.55f+(1-.84f*S(170,380,dist))*(.12f+.71f*a1);
 V out=(V{.0017f,.0032f,.0095f}+c*(gloss*rough*shadow)+glow+flicker+pearl*light*speck)*fade;
 float haze=expf(d.z*68.f);
 V bank=mix(V{.032f,.054f,.123f},V{.164f,.122f,.142f},dawn)*(.58f+.62f*bell((d.x+.079f)/.272f));
 return mix(out,bank*(.61f+.33f*open+.09f*halo),haze);
}
V renderRay(const Key&k,float x,float y){
 V d=unit(k.fw+(k.rt*(x-W*.5f)+k.up*(H*.5f+W*k.shift-y))*(36.f/(k.lens*W)));
 float dist=d.z<-.00001f?-k.o.z/d.z:5000;
 V c=trace(k,k.o,d,dist,false);
 if(c.x>=0)return c;
 if(d.z>=-.00001f)return heavens(d,false);
 return lake(k,k.o+d*dist,d,dist);
}
using Buf=vector<V>;
void effects(Buf&image);
float film(float x){
 x=max(0.f,x);
 float a=x*(2.25f*x+.193f)/(x*(2.16f*x+.77f)+.291f);
 return min(1.f,1.055f*powf(max(0.f,a),.4166667f)-.055f);
}
void draw(int i,const string&dest){
 double start=omp_get_wtime();
 frame=i;middle=at(frame);clockS=(frame-1)/30.f;hit=frame-HIT;
 open=S(12,65,frame);halo=bell(hit/8);dawn=S(137,160,frame);
 pix=W/1920.f;
 vector<Key> shutter;
 float shutterWidth=.41f-.18f*S(83,122,frame)-.115f*S(145,153,frame);
 constexpr int phases=16;
 for(int j=0;j<samples*phases;j++)shutter.push_back(at(frame+shutterWidth*((j+.5f)/(samples*phases)-.5f)));
 Buf im(size_t(W)*H);
 #pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  V sum{};int idx=y*W+x;
  float rx=rand01(idx+42),ry=rand01(idx+841);
  for(int j=0;j<samples;j++){
   float sx=samples>1?fract(rx+(j+.5f)*.75487766f):.5f;
   float sy=samples>1?fract(ry+(j+.5f)*.56984029f):.5f;
   sum+=renderRay(shutter[j*phases+int(rand01(3191u*idx+j*11723u)*phases)],x+sx,y+sy);
  }
  im[idx]=sum*(1.f/samples);
 }
 effects(im);
 vector<unsigned char> rgb(im.size()*3);
 float fade=S(1,9,frame)*S(254,236,frame);
 #pragma omp parallel for schedule(static)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){
  int idx=y*W+x; V v=im[idx];
  float r=sq((x-W*.5f)/W)+sq((y-H*.5f)/W);
  float vign=expf(-2.44f*r);
  v*=vign;
  float grain=(rand01(idx+197423*i)+rand01(idx+961925*i)-1)*2.05f;
  auto encode=[&](float a){return (unsigned char)clamp((255.f*max(0.f,film(a))+grain)*fade+.5f,0.f,255.f);};
  rgb[3*idx]=encode(v.x);rgb[3*idx+1]=encode(v.y);rgb[3*idx+2]=encode(v.z);
 }
 char f[1024];snprintf(f,sizeof(f),"%s/%04d.ppm",dest.c_str(),i);
 ofstream out(f,ios::binary);if(!out)throw runtime_error("missing output folder "+dest);
 out<<"P6\n"<<W<<" "<<H<<"\n255\n";out.write((char*)rgb.data(),rgb.size());out.close();
 cerr<<i<<"  "<<fixed<<setprecision(3)<<omp_get_wtime()-start<<" s"<<endl;
}
#include "optics.hpp"
int main(int argc,char**argv){
 if(argc<5){cerr<<"aube OUT WIDTH SAMPLES first[-last] [more...]\n";return 2;}
 string dir=argv[1];W=stoi(argv[2]);H=W*9/16;samples=stoi(argv[3]);
 if(W<160||W%16||samples<1)return 2;
 nameplate.read("titre");caption.read("devise");
 keys=load<Key>("build/H/mouvement.bin");
 auto tris=load<Triangle>("build/H/decor.bin");
 RTCDevice device=rtcNewDevice(nullptr);
 if(!device)throw runtime_error("Embree initialization failed");
 nave.build(device,tris,0);cle.build(device,tris,1);
 for(int i=4;i<argc;i++){
  string s=argv[i];auto j=s.find('-');int a=stoi(s),b=j==string::npos?a:stoi(s.substr(j+1));
  for(int k=a;k<=b;k++)draw(k,dir);
 }
 rtcReleaseScene(nave.scene);rtcReleaseScene(cle.scene);rtcReleaseDevice(device);
}

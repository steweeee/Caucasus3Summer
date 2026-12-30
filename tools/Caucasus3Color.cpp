// Изменение палитр блоков BC1 без повторной компрессии всей фотографии.
// Обработка автономных файлов по списку в stdin. Состав и порядок mip сохраняются.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

using namespace std;
struct RGB { float r,g,b; };
struct Block { uint16_t a,b; uint32_t ix; };
static_assert(sizeof(Block)==8);
static RGB summer[65536],source[65536];
static vector<unsigned char> sea(8192*3840);
static float unit(float x) { return clamp(x,0.f,1.f); }
static RGB mix(RGB a, RGB b, float t) {
    return {a.r+t*(b.r-a.r), a.g+t*(b.g-a.g), a.b+t*(b.b-a.b)};
}
static unsigned encode(RGB a) {
    return (unsigned(a.r*(31.f/255)+.5f)<<11) |
           (unsigned(a.g*(63.f/255)+.5f)<<5) | unsigned(a.b*(31.f/255)+.5f);
}
static void init() {
    for(int k=0;k<65536;k++) {
        float r=(k>>11)*255.f/31, g=((k>>5)&63)*255.f/63, b=(k&31)*255.f/31;
        source[k]={r,g,b};
        float y=.30f*r+.59f*g+.11f*b;
        // Наиболее заметная коррекция в тёмных лесах. Снег и белые крыши не тонируем.
        float land=unit((g-b+14)/23)*unit((r-b+25)/25);
        float shade=land*unit(y/26)*unit((128-y)/91);
        float dry=land*unit((r-g+12)/30)*unit((g-b+2)/20)*unit((197-y)/62);
        float green=land*unit((g-b)/24)*unit((166-y)/72);
        summer[k]={clamp(r+9*shade-8*dry,0.f,255.f),
                   clamp(g+11*shade+5*dry+3*green,0.f,255.f),
                   clamp(b+10*shade+1*dry+2*green,0.f,255.f)};
    }
}
static void adjust(Block &q, float amount, RGB water, bool detail) {
    RGB a=summer[q.a],b=summer[q.b];
    // Слабые перепады внутри блоков на ближних уровнях, сохраняем контрастные кромки.
    if(detail && q.a!=q.b) {
        float d=max({abs(a.r-b.r),abs(a.g-b.g),abs(a.b-b.b)});
        float weight=.145f*unit((42-d)/25);
        RGB orig=a;
        a=mix(a,b,weight);
        b=mix(b,orig,weight);
    }
    if(amount>0) {
        a=mix(a,water,amount);
        b=mix(b,water,amount);
    }
    unsigned p=encode(a),r=encode(b);
    // BC1 использует два режима. Нельзя случайно превратить индекс 3 в прозрачность.
    bool four=q.a>q.b;
    if(p==r && four) q.ix=0;
    else if((four && p<r) || (!four && p>r)) {
        swap(p,r);
        q.ix^=four?0x55555555u:(~(q.ix>>1)&0x55555555u);
    }
    q.a=p; q.b=r;
}
static bool process(int x,int y,const string& input,const string& output) {
    if(x<0 || x>=128 || y<0 || y>=60 || input==output) return false;
    ifstream in(input,ios::binary);
    char header[128];
    if(!in.read(header,128) || memcmp(header,"DDS ",4) || memcmp(header+84,"DXT1",4)) return false;
    int side,levels;
    memcpy(&side,header+12,4); memcpy(&levels,header+28,4);
    if((side!=2048 && side!=8192 && side!=4096) || levels<1 || levels>14) return false;
    ofstream out(output,ios::binary);
    out.write(header,128);
    RGB water=x>64?RGB{8.2f,31.8f,49.4f}:RGB{8.2f,41.f,49.4f};
    for(int level=0;level<levels;level++) {
        int n=max(1,(side>>level)/4);
        vector<Block> row(n);
        for(int j=0;j<n;j++) {
            if(!in.read((char*)row.data(),n*8)) return false;
            for(int i=0;i<n;i++) {
                float amount=0;
                if(x<36 || x>90) {
                    float u=(127-x)*64+(i+.5f)*64/n-.5f,v=(59-y)*64+(j+.5f)*64/n-.5f;
                    u=clamp(u,0.f,8190.99f); v=clamp(v,0.f,3838.99f);
                    int col=int(u),ln=int(v),k=ln*8192+col;
                    u-=col; v-=ln;
                    amount=((sea[k]*(1-u)+sea[k+1]*u)*(1-v)+
                            (sea[k+8192]*(1-u)+sea[k+8193]*u)*v)/255;
                }
                adjust(row[i],amount,water,level<2);
            }
            out.write((char*)row.data(),n*8);
        }
    }
    out.close();
    return out.good() && in.peek()==EOF;
}
int main(int argc,char**argv) {
    init();
    if(argc!=2 || !ifstream(argv[1],ios::binary).read((char*)sea.data(),sea.size())) return 1;
    int x,y;
    string input,output;
    while(cin>>x>>y) {
        cin.ignore();
        getline(cin,input);
        getline(cin,output);
        if(!process(x,y,input,output)) return 2;
        cout<<"ok"<<endl;
    }
    return 0;
}

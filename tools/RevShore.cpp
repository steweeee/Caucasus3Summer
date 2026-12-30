// Смешивание моря с фотопокрытием, блоки BC1. Геометрия и таблицы высот не меняются.
#define main initial_color_tool
#include "Caucasus3Color.cpp"
#undef main
static float readmask(const vector<unsigned char>& b,int n,float x,float y) {
    x=clamp(x,.0f,n-1.001f);
    y=clamp(y,.0f,n-1.001f);
    int i=x,j=y;
    x-=i;y-=j;
    int k=j*n+i;
    return ((1-x)*((1-y)*b[k]+y*b[k+n])+x*((1-y)*b[k+1]+y*b[k+1+n]))/255;
}
int main(int argc,char**argv){
    if(argc!=7)return 1;
    init();
    ifstream orig(argv[1],ios::binary),old(argv[2],ios::binary),mask(argv[3],ios::binary);
    ofstream dest(argv[4],ios::binary);
    int i=atoi(argv[5]),j=atoi(argv[6]);
    vector<unsigned char> amount(512*512),shoal(512*512),prev(66*66);
    if(!mask.read((char*)amount.data(),amount.size())||!mask.read((char*)shoal.data(),shoal.size())||!mask.read((char*)prev.data(),prev.size()))return 2;
    char hdr[128],tmp[128];
    orig.read(tmp,128);old.read(hdr,128);
    if(memcmp(tmp+84,"DXT1",4)||memcmp(hdr+84,"DXT1",4)||memcmp(tmp+12,hdr+12,8))return 3;
    int dim,levels;memcpy(&dim,hdr+12,4);memcpy(&levels,hdr+28,4);
    if((dim!=2048&&dim!=8192)||levels<12||levels>14)return 4;
    dest.write(hdr,128);
    for(int k=0;k<levels;k++){
        int n=max(1,(dim>>k)/4);
        vector<Block>a(n),b(n);
        for(int y=0;y<n;y++){
            if(!orig.read((char*)a.data(),8*n)||!old.read((char*)b.data(),8*n))return 5;
            for(int x=0;x<n;x++){
                float u=(x+.5f)*512/n,v=(y+.5f)*512/n;
                float alpha=readmask(amount,512,u-.5f,v-.5f);
                float was=readmask(prev,66,u/8+.5f,v/8+.5f);
                if(alpha<=0&&was<=0)continue;
                float near=readmask(shoal,512,u-.5f,v-.5f);
                if(was==1&&alpha==1&&near==0)continue;
                // Сохраняем видимые островки суши, светлый пляж и пирсы у кромки.
                RGB c=mix(source[a[x].a],source[a[x].b],.5f);
                float land=unit((c.r-c.b+2)/12)*unit((c.r-24)/25);
                if(i<64)alpha*=1-land*unit((near-.42f)*3.f);
                else alpha*=1-land*unit((near-.8f)*4.0f)*.65f;
                RGB deep=i<64?RGB{8.2f,31.8f,49.4f}:RGB{8.2f,41.f,49.4f};
                RGB shore=i<64?RGB{17,83,98}:RGB{27,77,73};
                RGB water=mix(deep,shore,near);
                b[x]=a[x];adjust(b[x],alpha,water,k<2);
            }
            dest.write((char*)b.data(),8*n);
        }
    }
    return !(dest.good()&&old.peek()==EOF&&orig.peek()==EOF);
}

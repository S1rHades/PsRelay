int main(void){
  enum{F=480,C=2,PK=200}; static int16_t in[F*C], out[F*C+64], all[(F+8)*C*PK];
  int ok = 1;
  // 1) step 1: exact passthrough (one sample late), across packets
  { AudioResampler r = {0}; size_t total = 0; int16_t prevlast = 0;
    for(int p=0;p<3;p++){
      for(int i=0;i<F;i++) for(int c=0;c<C;c++) in[i*C+c]=(int16_t)(p*1000+i);
      size_t n = audio_resample_stream(&r,in,F,C,1.0,out,F+32);
      ok &= n == F;
      if(p>0) ok &= out[0]==prevlast;               // the previous packet's last sample, then this one's
      for(size_t j=1;j<n;j++) ok &= out[j*C]==in[(j-1)*C];
      prevlast = in[(F-1)*C]; total += n; }
    printf("passthrough %s\n", ok?"exact":"WRONG"); }
  // 2) +0.3% / -0.3%: output length over many packets, and a smooth 1 kHz sine across joins
  for(int dir=-1; dir<=1; dir+=2){
    AudioResampler r = {0}; size_t total = 0; long g = 0;
    for(int p=0;p<PK;p++){
      for(int i=0;i<F;i++,g++) for(int c=0;c<C;c++) in[i*C+c]=(int16_t)(10000*sin(2*M_PI*1000*g/48000.0));
      size_t n = audio_resample_stream(&r,in,F,C,1.0+dir*0.003,all+total*C,F+32);
      total += n; }
    double expect = (double)F*PK/(1.0+dir*0.003);
    double maxjump=0; for(size_t j=1;j<total;j++){ double d=fabs((double)all[j*C]-all[(j-1)*C]); if(d>maxjump)maxjump=d; }
    int good = fabs((double)total-expect) < 3 && maxjump < 1400;
    for(size_t j=0;j<total;j++) good &= all[j*C]==all[j*C+1];
    printf("%s: %zu samples (expected %.0f), max step %.0f %s\n", dir>0?"faster":"slower", total, expect, maxjump, good?"ok":"BAD");
    ok &= good;
  }
  printf("%s\n", ok?"OK":"FAIL"); return !ok;
}

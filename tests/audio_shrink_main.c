int main(void){
  enum{F=480,C=2}; static int16_t in[F*C], out[F*C*2];
  // 1 kHz sine at 48 kHz, stereo
  for(int i=0;i<F;i++) for(int c=0;c<C;c++) in[i*C+c]=(int16_t)(10000*sin(2*M_PI*1000*i/48000.0));
  int ok = 1;
  for(int mode=0; mode<2; mode++){
    size_t n = mode ? audio_stretch(in,F,C,out) : audio_shrink(in,F,C,out);
    ok &= n == (size_t)(mode ? 489 : 470);                     // 2% longer / shorter
    ok &= out[0]==in[0] && out[(n-1)*C]==in[(F-1)*C];          // ends kept: no click at packet joins
    double maxjump=0; for(size_t j=1;j<n;j++){double d=fabs((double)out[j*C]-out[(j-1)*C]); if(d>maxjump)maxjump=d;}
    ok &= maxjump < 1400;                                      // a 1 kHz sine steps ~1309 per sample: no jumps
    for(size_t j=0;j<n;j++) ok &= out[j*C]==out[j*C+1];        // channels stay together
    printf("%s frames %zu maxstep %.0f\n", mode ? "stretch" : "shrink", n, maxjump);
  }
  ok &= audio_shrink(in,1,C,out)==1 && audio_stretch(in,1,C,out)==1;
  printf("%s\n", ok?"OK":"FAIL"); return !ok;
}

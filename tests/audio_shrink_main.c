int main(void){
  enum{F=480,C=2}; static int16_t in[F*C], out[F*C];
  // 1 kHz sine at 48 kHz, stereo
  for(int i=0;i<F;i++) for(int c=0;c<C;c++) in[i*C+c]=(int16_t)(10000*sin(2*M_PI*1000*i/48000.0));
  size_t n=audio_shrink(in,F,C,out);
  int ok = n==470;
  ok &= out[0]==in[0] && out[(n-1)*C]==in[(F-1)*C];         // ends kept: no click at packet joins
  double maxjump=0; for(size_t j=1;j<n;j++){double d=fabs((double)out[j*C]-out[(j-1)*C]); if(d>maxjump)maxjump=d;}
  ok &= maxjump < 1400;                                       // sine step at 1 kHz is ~1309; no discontinuities
  for(size_t j=0;j<n;j++) ok &= out[j*C]==out[j*C+1];         // channels stay together
  size_t n1=audio_shrink(in,1,C,out); ok &= n1==1;
  printf("frames %zu maxstep %.0f %s\n", n, maxjump, ok?"OK":"FAIL"); return !ok;
}

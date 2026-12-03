#include <chiaki/audioreceiver.h>
#include <chiaki/session.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
ChiakiErrorCode chiaki_mutex_init(ChiakiMutex *m, bool r){(void)m;(void)r;return CHIAKI_ERR_SUCCESS;}
ChiakiErrorCode chiaki_mutex_fini(ChiakiMutex *m){(void)m;return CHIAKI_ERR_SUCCESS;}
ChiakiErrorCode chiaki_mutex_lock(ChiakiMutex *m){(void)m;return CHIAKI_ERR_SUCCESS;}
ChiakiErrorCode chiaki_mutex_unlock(ChiakiMutex *m){(void)m;return CHIAKI_ERR_SUCCESS;}
void chiaki_log(ChiakiLog *l, ChiakiLogLevel lv, const char *f, ...){(void)l;(void)lv;(void)f;}
const char *chiaki_error_string(ChiakiErrorCode c){(void)c;return "";}
void chiaki_packet_stats_push_seq(ChiakiPacketStats *s, ChiakiSeqNum16 q){(void)s;(void)q;}
#ifdef PATCHED
extern volatile long psrelay_audio_late;
#endif
static int real, conc; static char out[4096];
static void cb(uint8_t *b, size_t n, void *u){(void)u; char t[16]; if(n){real++; snprintf(t,16,"%d ",b[0]);} else {conc++; snprintf(t,16,"C ");} strcat(out,t);}
static ChiakiAudioReceiver r;
static void pkt(int f){ uint8_t d[3]={(uint8_t)f,(uint8_t)(f-2),(uint8_t)(f-1)}; ChiakiTakionAVPacket p; memset(&p,0,sizeof p);
  p.frame_index=(ChiakiSeqNum16)f; p.codec=5; p.units_in_frame_total=3; p.units_in_frame_fec=(1<<8)|(2<<4)|1; p.data=d; p.data_size=3;
  chiaki_audio_receiver_av_packet(&r,&p);}
int main(int argc,char**argv){ (void)argc;
  ChiakiSession *s=calloc(1,sizeof *s); s->audio_sink.frame_cb=cb;
  chiaki_audio_receiver_init(&r,s,NULL);
  /* argv[1]: comma list of frame numbers in arrival order */
  char *q=strdup(argv[1]); for(char *t=strtok(q,","); t; t=strtok(NULL,",")) pkt(atoi(t));
  printf("real=%d concealed=%d late=%ld | %s\n",real,conc,LATE,out); return 0;}

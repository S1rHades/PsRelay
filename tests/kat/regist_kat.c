/* Known-answer generator for PSRelay's pairing port.
 * Build against chiaki-ng's own rpcrypt.c:
 *   gcc -I<chiaki-ng>/lib/include tests/kat/regist_kat.c <chiaki-ng>/lib/src/rpcrypt.c -lcrypto -o kat
 * Mirrors the PS5 branch of chiaki_regist_request_payload_format (lib/src/regist.c),
 * using chiaki-ng's real crypto functions. */
#include <chiaki/rpcrypt.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

static void hex(const char *k, const uint8_t *b, size_t n) {
	printf("\"%s\": \"", k);
	for(size_t i=0;i<n;i++) printf("%02x", b[i]);
	printf("\"");
}

static const char *b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
static void base64_8(const uint8_t *in, char *out) {
	int o=0;
	for(int i=0;i<8;i+=3){
		uint32_t v = in[i]<<16 | (i+1<8?in[i+1]:0)<<8 | (i+2<8?in[i+2]:0);
		out[o++]=b64[(v>>18)&63]; out[o++]=b64[(v>>12)&63];
		out[o++]= i+1<8 ? b64[(v>>6)&63] : '=';
		out[o++]= i+2<8 ? b64[v&63] : '=';
	}
	out[o]=0;
}

int main(int argc, char **argv) {
	/* args: ambassador_hex pin account_hex body_hex */
	uint8_t amb[16], acc[8], body[256]; size_t body_len = strlen(argv[4])/2;
	for(int i=0;i<16;i++) sscanf(argv[1]+2*i, "%2hhx", &amb[i]);
	for(int i=0;i<8;i++) sscanf(argv[3]+2*i, "%2hhx", &acc[i]);
	for(size_t i=0;i<body_len;i++) sscanf(argv[4]+2*i, "%2hhx", &body[i]);
	uint32_t pin = (uint32_t)strtoul(argv[2], NULL, 10);
	ChiakiTarget target = CHIAKI_TARGET_PS5_1;

	uint8_t buf[0x400]; memset(buf, 'A', 0x1e0);
	size_t key_0_off = buf[0x18D] & 0x1F, key_1_off = buf[0] >> 3;
	ChiakiRPCrypt crypt; uint8_t aero[16];
	chiaki_rpcrypt_init_regist(&crypt, target, amb, key_0_off, pin);
	chiaki_rpcrypt_aeropause(target, key_1_off, aero, crypt.ambassador);
	memcpy(buf + 0xc7, aero + 8, 8);
	memcpy(buf + 0x191, aero, 8);
	char acc_b64[16]; base64_8(acc, acc_b64);
	int n = snprintf((char *)buf + 0x1e0, sizeof(buf) - 0x1e0,
		"Client-Type: %s\r\nNp-AccountId: %s\r\n",
		"dabfa2ec873de5839bee8d3f4c0239c4282c07c25c6077a2931afcf0adc0d34f", acc_b64);
	chiaki_rpcrypt_encrypt(&crypt, 0, buf + 0x1e0, buf + 0x1e0, n);

	uint8_t dec[256]; chiaki_rpcrypt_decrypt(&crypt, 0, body, dec, body_len);
	printf("{"); hex("ambassador", amb, 16); printf(", \"pin\": %u, ", pin); hex("account", acc, 8);
	printf(", "); hex("bright", crypt.bright, 16); printf(", "); hex("aeropause", aero, 16);
	printf(", "); hex("payload", buf, 0x1e0 + n); printf(", "); hex("body", body, body_len);
	printf(", "); hex("body_decrypted", dec, body_len); printf("}\n");
	return 0;
}

// Pacote público: usa as versões antigas (GLIBC_2.0, i386) destas funções, para o executável feito num
// sistema recente abrir também em distribuições com glibc 2.38 ou mais nova. Só entra com -include (ver tools/compilar_publico.sh).
#if defined(__linux__) && defined(__i386__) && !defined(__ASSEMBLER__)
__asm__(".symver fmod,fmod@GLIBC_2.0");
__asm__(".symver fmodf,fmodf@GLIBC_2.0");
__asm__(".symver sqrtf,sqrtf@GLIBC_2.0");
__asm__(".symver asinf,asinf@GLIBC_2.0");
__asm__(".symver acosf,acosf@GLIBC_2.0");
__asm__(".symver atan2f,atan2f@GLIBC_2.0");
__asm__(".symver log10f,log10f@GLIBC_2.0");
#endif

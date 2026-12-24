// GERADO por tools/procview/build.sh --jogo a partir de JOGO.txt. Nao editar.
#define REN_PROC_GEN(id, ref, h) internal void RenProcGen_##id(RenProc *b, unsigned seed, int lod)
#include "gen_teste.c"
global_variable const RenProcGenDef g_renProcGens[] = {
    {"teste_totem", "", 1.6f, RenProcGen_teste_totem},
};

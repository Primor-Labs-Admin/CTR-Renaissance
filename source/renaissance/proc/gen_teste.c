// Objeto de teste do caminho procedural no jogo (REN_PROC_TEST=teste_totem): um totem com os 5 materiais.
REN_PROC_GEN(teste_totem, "", 1.6)
{
	const float barrel[] = {0.30f, 0.0f, 0.36f, 0.12f, 0.40f, 0.30f, 0.36f, 0.48f, 0.30f, 0.60f};
	(void)lod;
	RenProc_Hex(b, 0x9a6a3c);
	RenProc_Lathe(b, barrel, 5, 24);
	RenProc_Material(b, REN_PM_METAL);
	RenProc_Hex(b, 0xb8bcc4);
	RenProc_Cyl(b, RenV3(0, 0.28f, 0), RenV3(0, 0.33f, 0), 0.41f, 0.41f, 24, 3);
	RenProc_Material(b, REN_PM_GLOSSY);
	RenProc_Hex(b, 0xe02020);
	RenProc_Box(b, RenV3(0, 0.80f, 0), RenV3(0.22f, 0.20f, 0.22f), 0.03f);
	RenProc_Material(b, REN_PM_MATTE);
	RenProc_Hex(b, 0x8a8478);
	RenProc_Blob(b, RenV3(0, 1.22f, 0), RenV3(0.24f, 0.22f, 0.24f), 12, 16, 0.2f, 1.5f, seed);
	RenProc_Material(b, REN_PM_EMISSIVE);
	RenProc_Hex(b, 0xffd060);
	RenProc_Blob(b, RenV3(0, 1.52f, 0), RenV3(0.08f, 0.08f, 0.08f), 8, 12, 0.0f, 1.0f, seed);
	RenProc_Material(b, REN_PM_FOLIAGE);
	RenProc_Hex(b, 0x3f9a3a);
	{
		const RenVec3 sp[4] = {RenV3(0.2f, 1.0f, 0), RenV3(0.5f, 1.2f, 0), RenV3(0.8f, 1.2f, 0), RenV3(1.0f, 1.0f, 0)};
		const float w[4] = {0.04f, 0.12f, 0.10f, 0.01f};
		RenProc_Blade(b, sp, w, 4, RenV3(0, 0, 1), 0.2f);
	}
	RenProc_Material(b, REN_PM_MATTE);
}

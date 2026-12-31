; Yellow's palettes. What needs no change has two hashes in patch/engine.asm; most of this is code for the Game Boy Color
;@@ engine/gfx/palettes.asm InitPartyMenuBlkPacket 480bdd59
InitPartyMenuBlkPacket:
; the menu is drawn again: each bar keeps its colour until its turn
	ld a, [gPalCmd]
	cp SET_PAL_PARTY_MENU
	ret z
	jp GGClearRowSubs
;@@ engine/gfx/palettes.asm YellowIntroPaletteAction 7f53b92b
;@@ engine/gfx/palettes.asm LoadOverworldPikachuFrontpicPalettes 82918348
;@@ engine/gfx/palettes.asm GetPal_Pikachu fb924a32
;@@ engine/gfx/palettes.asm _SendSGBPacket 322f6172
;@@ engine/gfx/palettes.asm EmptyFunc3
;= all
;@@ engine/gfx/palettes.asm GetCGBBasePalAddress d10213ab
;@@ engine/gfx/palettes.asm DMGPalToCGBPal 38c06578
;@@ engine/gfx/palettes.asm TransferCurBGPData 13c0cd32
;@@ engine/gfx/palettes.asm BufferBGPPal b94b1d10
;@@ engine/gfx/palettes.asm TransferBGPPals 658f925c
;@@ engine/gfx/palettes.asm TransferCurOBPData 1889814a
;@@ engine/gfx/palettes.asm TransferPalColorLCDEnabled 030e1232
;@@ engine/gfx/palettes.asm TransferPalColorLCDDisabled 706c5c64
;@@ engine/gfx/palettes.asm _UpdateCGBPal_BGP_CheckDMG fe3c4e08
;@@ engine/gfx/palettes.asm _UpdateCGBPal_BGP 3efc3031
;@@ engine/gfx/palettes.asm _UpdateCGBPal_OBP f0089732
;@@ engine/gfx/palettes.asm TranslatePalPacketToBGMapAttributes 374de0df
;@@ engine/gfx/palettes.asm PalPacketPointers aab02e36
;@@ engine/gfx/palettes.asm palPacketPointers ff58d7de
;@@ engine/gfx/palettes.asm palPacketPointersEnd
;@@ home/cgb_palettes.asm *
; GGPalettes looks at the registers in every V-blank

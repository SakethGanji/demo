rule Nsis_installer_marker { meta: purpose = "installer detection" strings: $a = "NullsoftInst" ascii condition: $a }
rule Pe_dos_stub { meta: purpose = "PE sanity" strings: $a = "This program cannot be run in DOS mode" ascii condition: uint16(0) == 0x5A4D and $a }
rule Elf_with_printf { meta: purpose = "ELF libc printf user" strings: $p = "printf" ascii condition: uint32(0) == 0x464c457f and $p }
rule Macro_vba_attribute { meta: purpose = "VBA module source in OLE" strings: $v = "VBA" ascii wide condition: uint32(0) == 0xe011cfd0 and $v }

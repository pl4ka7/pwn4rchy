rule Pwn4rchy_Synthetic_Marker {
  meta:
    description = "Harmless Pwn4rchy YARA exercise"
  strings:
    $marker = "PWN4RCHY_SYNTHETIC_ANALYSIS_SAMPLE" ascii
  condition:
    $marker
}

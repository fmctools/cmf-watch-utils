.syntax unified
.thumb
.cpu cortex-m4
.section .text
.global probe_memcpy
.thumb_func
probe_memcpy:
 mov r3,r0
 cbz r2,2f
1:
 ldrb r12,[r1],#1
 strb r12,[r3],#1
 subs r2,#1
 bne 1b
2:
 bx lr
.balign 32
.global probe_memset
.thumb_func
probe_memset:
 mov r3,r0
 cbz r2,2f
1:
 strb r1,[r3],#1
 subs r2,#1
 bne 1b
2:
 bx lr

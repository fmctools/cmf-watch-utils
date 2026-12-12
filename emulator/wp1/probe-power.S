.syntax unified
.thumb
.cpu cortex-m4
.section .text
.global wp1_battery_capacity
.thumb_func
wp1_battery_capacity:
 ldr r3, =0x400fffe4
 ldr r3, [r3]
 cmp r3, #100
 bhi 1f
 mov r0, r3
 bx lr
1:
 push.w {r0,r1,r4,r5,r6,r7,r8,lr}
 ldr r5, =0x1801b920
 ldrh.w r7, [r5,#0x142]
 ldr.w pc, =0x100b40db

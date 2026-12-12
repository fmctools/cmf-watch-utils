source -encoding utf-8 [file join [file dirname [info script]] wp1-mask.tcl]

.controls.label configure -text {SIDE BUTTON}
pack forget .controls.wheel
set logFile(uart) uart0.log
set logFile(qemu) qemu.log
pack forget .logs.headqemu
.status configure -text {Watch Pro · UI preview · 11.0.0.57}
proc send_event {event} {
 global events
 set type [lindex $event 0]
 if {$type eq "t"} {set event "touch [lindex $event 2] [lindex $event 3] [lindex $event 1]"}
 if {$type eq "c"} {set event "button [lindex $event 1]"}
 if {$type eq "r"} {return}
 puts $events $event
}
proc touch {state x y} {
 global touching wp1InsetX wp1InsetY motion motionTimer wp1MaskRows
 if {$state eq "start" && ($x<$wp1InsetX || $y<$wp1InsetY || $x>=$wp1InsetX+410 || $y>=$wp1InsetY+502)} {return}
 set x [expr {max(0,min(409,$x-int($wp1InsetX)))}]
 set y [expr {max(0,min(501,$y-int($wp1InsetY)))}]
 if {$state eq "start"} {
  lassign [lindex $wp1MaskRows $y] left right
  if {$x<$left || $x>=$right} {return}
  focus .panel;set touching 1
 }
 if {!$touching} {return}
 if {$state eq "end"} {flush_motion;set touching 0}
 if {$state eq "move"} {
  set motion "t 1 $x $y"
  if {$motionTimer eq {}} {set motionTimer [after 10 flush_motion]}
 } else {send_event "t $touching $x $y"}
}
proc save_snapshot {} {
 global run wp1MaskRows
 set path [tk_getSaveFile -initialdir $run -initialfile watch-pro.png -defaultextension .png]
 if {$path ne {}} {
  set image [image create photo -width 410 -height 502]
  try {
   for {set y 0} {$y<502} {incr y} {
    lassign [lindex $wp1MaskRows $y] left right
    if {$right>$left} {$image copy watch_frame -from $left $y $right [expr {$y+1}] -to $left $y}
   }
   $image write $path -format png
  } finally {image delete $image}
 }
}
pack forget .controls.captureFrame
proc open_sensors {} {
 if {[winfo exists .advanced]} {raise .advanced;return}
 toplevel .advanced -background #1a1a1a -padx 12 -pady 12
 wm title .advanced {Watch Pro - Simulation}
 ttk::notebook .advanced.tabs
 pack .advanced.tabs -fill both -expand 1
 foreach {key title help} {
  motion Motion {Acceleration in g. A watch resting flat normally reads about 1 g on its Z axis.}
  power Power {Battery voltage and charger input. The watch filters these readings.}
  gps GPS {Synthetic GPS coordinates in decimal degrees, for example 51.5074 and -0.1278.}
  diagnostics Diagnostics {Raw driver test inputs. Optical samples are not heart-rate or oxygen values. Microphone input is a synthetic test tone.}
 } {
  frame .advanced.tabs.$key -background #1a1a1a -padx 12 -pady 10
  .advanced.tabs add .advanced.tabs.$key -text $title
  label .advanced.tabs.$key.help -text $help -wraplength 330 -justify left -background #1a1a1a -foreground #aaaaaa
  pack .advanced.tabs.$key.help -fill x -pady {0 12}
 }
 global wp1Inputs
 set i 0
 foreach {name caption low high initial} $wp1Inputs {
  if {[string match accel-* $name]} {set tab motion} elseif {[string match gps-* $name]} {set tab gps} elseif {$name in {battery-mv charger-present charge-current-ma}} {set tab power} else {set tab diagnostics}
  switch -glob -- $name {
   accel-*-mg {set caption "[string toupper [string index $name 6]] acceleration (g)";set low -16;set high 16;set initial [expr {$initial/1000.0}]}
   gps-latitude-e7 {set caption {Latitude (degrees)};set low -90;set high 90;set initial [expr {$initial/10000000.0}]}
   gps-longitude-e7 {set caption {Longitude (degrees)};set low -180;set high 180;set initial [expr {$initial/10000000.0}]}
   gps-fix {set caption {GPS position available}}
   charger-present {set caption {Charger connected}}
   mic-amplitude {set caption {Test microphone signal (%) };set low 0;set high 100;set initial 0}
   soc-temperature-adc {set caption {Chip temperature (C)};set low 0;set high 80;set initial 25}
  }
  if {![info exists ::wp1Value($name)]} {set ::wp1Value($name) $initial}
  set row .advanced.tabs.$tab.r$i
  frame $row -background #1a1a1a -pady 4
  label $row.label -text $caption -background #1a1a1a -foreground #d8d8d8 -anchor w
  spinbox $row.value -increment 0.1 -from $low -to $high -textvariable ::wp1Value($name) -width 18 -background #2a2a2a -foreground white
  button $row.apply -text Apply -background #2a2a2a -foreground white -command [list wp1_apply $name $low $high]
  pack $row.label -side top -fill x
  pack $row.value $row.apply -side left -padx 3
  pack $row -fill x
  incr i
 }
}
proc wp1_apply {name low high} {
 global wp1Value
 set value $wp1Value($name)
 if {![regexp {^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$} $value] || $value<$low || $value>$high} {tk_messageBox -icon error -message "Enter a number from $low to $high";return}
 switch -glob -- $name {
  accel-*-mg {set value [expr {round($value*1000)}]}
  gps-*-e7 {set value [expr {round($value*10000000)}]}
  mic-amplitude {set value [expr {round($value*32767/100.0)}]}
  soc-temperature-adc {set value [expr {round((4532-$value*10)*1024/1751.0)}]}
  default {if {$value != round($value)} {tk_messageBox -icon error -message {This input requires a whole number};return};set value [expr {round($value)}]}
 }
 send_event "sensor $name $value"
}


rename poll_log wp1_poll_log_once
proc poll_log {} {
 wp1_poll_log_once
 global openLog
 if {$openLog ne {} && [winfo exists .logs.body$openLog.text]} {.logs.body$openLog.text see end}
}

proc wp1_sync_time {} {
 set zone [clock format [clock seconds] -format %z]
 scan [string range $zone 1 2] %d hours
 scan [string range $zone 3 4] %d minutes
 set offset [expr {($hours*60+$minutes)*60}]
 if {[string index $zone 0] eq "-"} {set offset [expr {-$offset}]}
 send_event "time [clock seconds] $offset"
}
after 8000 wp1_sync_time

*-------------------------------------------------------------------------------
*--- (0) Set globals
*-------------------------------------------------------------------------------
clear all


global pathdat "path\dta"
global pathgraph "path\graph"
global pathtab "path\tables"



	
*-------------------------------------------------------------------------------
*--- (1) Preparing data for estimation  
*-------------------------------------------------------------------------------
use "$pathdat/air_pollution.dta", clear
set scheme s1color
set matsize 2000, permanently

replace meanfuel=meanfuel*100
gen fuelinter= meanfuel*treatgroup*post

gen inter=0
replace inter= 1 if treatgroup==1 & post==1
keep if typeofstation==3
replace aqi=log(aqi)


*-------------------------------------------------------------------------------
*--- (2)  Main Visual Support: Generates Figures 1 and A.2 
*------------------------------------------------------------------------------- 

preserve
cap drop help
gen help=dow+7 if year==2022
replace help=dow if year<2022
rename aqi AQI
drop if feiertag==1
drop if ferien==1
local depvar "AQI"
foreach x in `depvar' {
sa "$pathdat/intermediate.dta", replace

statsby, by(help treat month) : ci means AQI, level(99) 
twoway rcap lb ub help if treat==0 & month==5, title("vs") lpattern(solid dash) lc(black grey)  lc(blue) xline(6.5)|| ///
connected mean help if treat==0 & month==5 , lc(grey) lpattern(dot) mc(blue) || rcap lb ub help if treat==0 & month==6, lc(red) || ///
 connected mean help if treat==0 & month==6, lc(grey) lpattern(dot) mc(red) xlabel(0(1)13) || rcap lb ub help if treat==1 & month==5, lc(blue) || ///
 connected mean help if treat==1 & month==5 , lc(grey) lpattern(dot) mc(blue) || rcap lb ub help if treat==1 & month==6, lc(red) || ///
 connected mean help if treat==1 & month==6, lc(grey) lpattern(dot) mc(red) xlabel(0 "Sun" 1 "Mon" 2 "Tues" 3 "Wed" 4 "Thur" 5 "Fri" 6 ////
 "Sat" 7 "Sun" 8 "Mon" 9 "Tues" 10 "Wed" 11 "Thur" 12 "Fri" 13 "Sat", angle(vertical)) ///
 legend(order(1 "May" 3 "June")) xtitle("Days of the Week") ytitle("log(`x')") text( 3.72 2 "2018/2019", place(se) s(4) just(left) margin(l+5 t+1 b+1) width(20)) ///
text( 3.72 9 "2022", place(se) s(4) just(left) margin(l+5 t+1 b+2) width(20) )

graph export "$pathgraph/ci_trendnew.pdf", replace
}
restore


preserve
cap drop help
gen help=dow
rename aqi AQI
drop if feiertag==1
drop if ferien==1
local depvar "AQI"
foreach x in `depvar' {
sa "$pathdat/intermediate.dta", replace

statsby, by(help treat month) : ci means AQI, level(99) 
twoway rcap lb ub help if treat==0 & month==5, lpattern(solid dash) lc(black grey)  lc(blue) xline(6.5)|| ///
connected mean help if treat==0 & month==5 , lc(grey) lpattern(dot) mc(blue) ||  ///
|| rcap lb ub help if treat==1 & month==5, lc(red) ||  ///
connected mean help if treat==1 & month==5 , lc(grey) lpattern(dot) mc(red) xlabel(0 "Sun" 1 "Mon" 2 "Tues" 3 "Wed" 4 "Thur" 5 "Fri" 6 "Sat", angle(vertical)) ///
legend(order(1 "2018/2019" 3 "2022")) xtitle("Days of the Week") ytitle("log(`x')") 

graph export "$pathgraph/ci_pretrendnew.pdf", replace
}
restore



*-------------------------------------------------------------------------------
*--- (2)  Fuel price development: Figure A.1
*------------------------------------------------------------------------------- 

use "$pathdat/gasoline_prices.dta", clear 


set scheme plotplain
format date %tdMon/DD

twoway line mdiesel date ||  line mmeanfuel date, legend(label(1 "Diesel") label(2 "Gasoline") rows(1) position(6)) ytitle("Price in Euro") xtitle("Date in 2022") 
graph export "$pathgraph/development_fuels_2022.pdf", replace 

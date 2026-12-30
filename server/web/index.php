<?php
date_default_timezone_set('Europe/Bratislava');

$localTimezone = new DateTimeZone('Europe/Bratislava');
$utcTimezone = new DateTimeZone('UTC');
$utcCutover = new DateTimeImmutable('2027-01-01 00:00:00', $localTimezone)
    ->setTimezone($utcTimezone);

@include"_config.php";

if (isset($_GET["room"])) $room=$_GET["room"];
if (isset($_POST["room"])) $room=$_POST["room"];

if (isset($_GET["nodes"])) $nodes=$_GET["nodes"];
if (empty($_POST["nodes"])) $_POST["nodes"]=$nodes;
if (isset($_POST["nodes"])) $nodes=$_POST["nodes"];

if (empty($_GET["day"])) $day=Date("d");
if (isset($_GET["day"])) $day=$_GET["day"];

if (empty($_GET["month"])) $month=Date("m");
if (isset($_GET["month"])) $month=$_GET["month"];

if (empty($_GET["year"])) $year=Date("Y");
if (isset($_GET["year"])) $year=$_GET["year"];

if (empty($_GET["hour"])) $hour=Date("H");
if (isset($_GET["hour"])) $hour=$_GET["hour"];

if (empty($_GET["minute"])) $minute=Date("i");
if (isset($_GET["minute"])) $minute=$_GET["minute"];

if (empty($_GET["second"])) $second=Date("s");
if (isset($_GET["second"])) $second=$_GET["second"];

// Validate the selected local calendar date.
if (!checkdate((int)$month, (int)$day, (int)$year)) {
 $now = new DateTimeImmutable('now', $localTimezone);
 $day = $now->format('d');
 $month = $now->format('m');
 $year = $now->format('Y');
}

$selectedDate = sprintf('%04d-%02d-%02d', (int)$year, (int)$month, (int)$day);
$localStart = new DateTimeImmutable($selectedDate . ' 00:00:00', $localTimezone);
$localEnd = $localStart->modify('+1 day');

// Historical rows (through 2026-12-31) remain local wall-clock values.
// Rows from 2027-01-01 onward are stored as UTC.
if ($localStart < $utcCutover) {
 $queryStart = $localStart;
 $queryEnd = $localEnd;
 $recordTimezone = $localTimezone;
} else {
 $queryStart = $localStart->setTimezone($utcTimezone);
 $queryEnd = $localEnd->setTimezone($utcTimezone);
 $recordTimezone = $utcTimezone;
}

$self = $_SERVER["PHP_SELF"];
?>

<!DOCTYPE html PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN" "http://www.w3.org/TR/html4/loose.dtd">
<html>
<head>
 <title> Temperature & Humidity </title>
 <link rel="SHORTCUT ICON" href="favicon.ico" type="image/x-icon">
 <meta http-equiv="Expires" CONTENT="Sun, 12 May 2003 00:36:05 GMT">
 <meta http-equiv="Pragma" CONTENT="no-cache">
 <meta http-equiv="Content-Type" content="text/html; charset=utf-8">
 <meta http-equiv="Cache-control" content="no-cache">
 <meta http-equiv="Content-Language" content="sk">
 <meta http-equiv="refresh" content="360">
 <meta name="google-site-verification" content="GHY_X_yeijpdBowWr_AKSMWAT8WQ-ILU-Z441AsYG9A">
 <meta name="GOOGLEBOT" CONTENT="noodp">
 <meta name="pagerank" content="10">
 <meta name="msnbot" content="robots-terms">
 <meta name="msvalidate.01" content="B786069E75B8F08919826E2B980B971A">
 <meta name="revisit-after" content="2 days">
 <meta name="robots" CONTENT="index, follow">
 <meta name="alexa" content="100">
 <meta name="distribution" content="Global">
 <meta name="keywords" lang="sk" content="temperature, temp, humidity, hum">
 <meta name="description" content="Webpage for Temperature and Humidity">
 <meta name="Author" content="ZTK-Comp WEBHOSTING">
 <meta name="copyright" content="(c) 2023 ZTK-Comp">
 <link href="calendar.css" type="text/css" rel="stylesheet">
</head>
<body bgcolor="silver">

<?php

$queryStartSql = mysqli_real_escape_string($spojenie, $queryStart->format('Y-m-d H:i:s'));
$queryEndSql = mysqli_real_escape_string($spojenie, $queryEnd->format('Y-m-d H:i:s'));

$list_db_node = mysqli_query($spojenie,"SELECT DISTINCT(node) FROM $MySQL_table1 WHERE date >= '$queryStartSql' AND date < '$queryEndSql' order by node asc");
$list_db_node_row = mysqli_num_rows ($list_db_node);

if ( $nodes == '' ) {
 $selected_node=" >>> Vyberte si zariadenie <<< ";
 $db_node = '';
} else {
 $selected_node = " >>> Vybrane: ".$nodes." <<< ";
 $db_node = $nodes;
}


echo "<table border=\"0\" width=\"260\" align=\"center\">
 <tr>
  <td align=\"center\">
   <form method=\"post\" action=\"".$self."?year=".$year."&amp;month=".$month."&amp;day=".$day."&amp;nodes=".$nodes."\">
    <select name=\"nodes\">
     <option value=\"".$nodes."\" selected> ".$selected_node."</option>
";

 for ($i = 1; $i <= $list_db_node_row; $i++) {
  $nodeentries = mysqli_fetch_array($list_db_node, MYSQLI_ASSOC);
  $nodes=$nodeentries["node"];
   if ($nodes == "e6616408436a6d21") {$room="Obyvacka";}
   if ($nodes == "xxxxxxxxxxxxxxxx") {$room="Spalna";}
   if ($nodes == "xxxxxxxxxxxxxxxx") {$room="Detska";}
   if ($nodes == "xxxxxxxxxxxxxxxx") {$room="Kuchyna";}
   if ($nodes == "xxxxxxxxxxxxxxxx") {$room="Predsien";}
   if ($nodes == "xxxxxxxxxxxxxxxx") {$room="Kupelna";}
   if ($nodes == "00000000c8490d90") {$room="Kosice-KVP-Sever";}
   if ($nodes == "xxxxxxxxxxxxxxxx") {$room="Kosice-KVP-Juh";}
   if ($nodes == "00000000ac48fd74") {$room="Strba";}

   echo "     <option value=\"".$nodes."\"> ".$i." ".$nodes." => ".$room."</option>
";
}

echo "    </select>
    <input type=\"submit\" value=\"Potvrdit\">
   </form>
  </td>
 </tr>
</table>\n\n";



$list_db = mysqli_query($spojenie,"SELECT * FROM $MySQL_table1 WHERE node='$db_node' AND date >= '$queryStartSql' AND date < '$queryEndSql' and temp IS NOT NULL and hum IS NOT NULL and press IS NOT NULL order by date asc");
$list_db_row =  mysqli_num_rows ($list_db);

$marker_body_temp = '';
$marker_body_hum = '';
$marker_body_press = '';
$marker_body_cpu = '';


for ($i = 1; $i <= $list_db_row; $i++) {
 $entries = mysqli_fetch_array ($list_db);
 $recordDate = new DateTimeImmutable($entries['date'], $recordTimezone);
 $recordDate = $recordDate->setTimezone($localTimezone);
 $date = $recordDate->format('Y,n,j,G,i');


 $temp = str_replace(",","",$entries['temp']);
 $marker_body_temp = $marker_body_temp.'		{ x: new Date('.$date.'), y: '.$temp.'}, 
';


 $hum = str_replace(",","",$entries['hum']);
 $marker_body_hum = $marker_body_hum.'            { x: new Date('.$date.'), y: '.$hum.'},
';


 $press = str_replace(",","",$entries['press']);
 $marker_body_press = $marker_body_press.'            { x: new Date('.$date.'), y: '.$press.'},
';


 $cpu = str_replace(",","",$entries['cputemp']);
 $marker_body_cpu = $marker_body_cpu.'            { x: new Date('.$date.'), y: '.$cpu.'},
';

};


################# KALENDAR #################
include('calendar.php');
################# KALENDAR #################

if ($db_node != '') {
 
?>

<script>
window.onload = function () {
 
// Temperature Start
var chartTemp = new CanvasJS.Chart("chartContainerTemp", {
	animationEnabled: true,
	title:{
		text: "Actual temperature is <?php echo $temp."°C for node ".$db_node." at ".$day.'.'.$month.'.'.$year;?>"
	},
	axisY: {
		title: "Temperature in °C",
		valueFormatString: "##.#",
		suffix: "",
		prefix: ""
	},
        axisX: {
                valueFormatString: "HH:mm"
        },
	data: [{
		type: "spline",
		markerSize: 2,
		xValueFormatString: "HH:mm",
		yValueFormatString: "##.#",
		xValueType: "dateTime",
		dataPoints: [
<?php echo $marker_body_temp;?>
		]
	}]
});
// Temperature End
 
 
// Humidity Start
var chartHum = new CanvasJS.Chart("chartContainerHum", {
        animationEnabled: true,
        title:{
                text: "Actual humidity is <?php  echo $hum."% for node ".$db_node." at ".$day.'.'.$month.'.'.$year;?>"
        },
        axisY: {
                title: "Humidity in %",
                valueFormatString: "##.#",
                suffix: "",
                prefix: ""
        },
        axisX: {
                valueFormatString: "HH:mm"
        },
        data: [{
                type: "spline",
                markerSize: 2,
                xValueFormatString: "HH:mm",
                yValueFormatString: "##.#",
                xValueType: "dateTime",
                dataPoints: [
<?php echo $marker_body_hum;?>
                ]
        }]
});
// Humidity End


// Pressure Start
var chartPress = new CanvasJS.Chart("chartContainerPress", {
        animationEnabled: true,
        title:{
               text: "Actual pressure is <?php  echo $press." hPa for node ".$db_node." at ".$day.'.'.$month.'.'.$year;?>"
        },
        axisY: {
                title: "Pressure in hPa",
                valueFormatString: "##.#",
                suffix: "",
               prefix: ""
        },
        axisX: {
                valueFormatString: "HH:mm"
        },
        data: [{
                type: "spline",
                markerSize: 2,
                xValueFormatString: "HH:mm",
                yValueFormatString: "##.#",
                xValueType: "dateTime",
                dataPoints: [
<?php echo $marker_body_press;?>
                ]
        }]
});
// Pressure End


// CPU Start
var chartCPU = new CanvasJS.Chart("chartContainerCPU", {
        animationEnabled: true,
        title:{
                text: "Actual CPU temperature is <?php  echo $cpu." °C for node ".$db_node." at ".$day.'.'.$month.'.'.$year;?>"
        },
        axisY: {
                title: "CPU Temperature in °C",
                valueFormatString: "##.#",
                suffix: "",
                prefix: ""
        },
        axisX: {
                valueFormatString: "HH:mm"
        },
        data: [{
                type: "spline",
                markerSize: 2,
                xValueFormatString: "HH:mm",
                yValueFormatString: "##.#.",
                xValueType: "dateTime",
                dataPoints: [
<?php echo $marker_body_cpu;?>
                ]
        }]
});
// CPU End



chartTemp.render();
chartHum.render();
//chartPress.render();
chartCPU.render();


}
</script>
<script src="canvasjs.min.js"></script>


<div id="chartContainerTemp" style="height: 200px; width: 800px; text-align:center; margin:0 auto;"></div> <br>
<div id="chartContainerHum" style="height: 200px; width: 800px; text-align:center; margin:0 auto;"></div> <br>
<div id="chartContainerCPU" style="height: 200px; width: 800px; text-align:center; margin:0 auto;"></div> <br>


<?php
} 
 mysqli_close($spojenie);
?>
</body>
</html>


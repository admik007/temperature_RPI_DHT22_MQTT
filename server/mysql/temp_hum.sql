--
-- Table structure for table `temp_hum`
--

DROP TABLE IF EXISTS `temp_hum`;
CREATE TABLE `temp_hum` (
  `date` datetime NOT NULL,
  `node` varchar(22) DEFAULT NULL,
  `mac` varchar(17) DEFAULT NULL,
  `temp` text NOT NULL,
  `hum` text NOT NULL,
  `press` text NOT NULL,
  `cputemp` text NOT NULL
) ENGINE=MyISAM DEFAULT CHARSET=latin1 COLLATE=latin1_swedish_ci;

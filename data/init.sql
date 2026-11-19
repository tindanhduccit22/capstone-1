-- MySQL dump 10.13  Distrib 8.0.42, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: chatbot_db
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `Course`
--

DROP TABLE IF EXISTS `Course`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Course` (
  `course_code` varchar(10) NOT NULL,
  `course_name` varchar(255) NOT NULL,
  `credits` tinyint unsigned NOT NULL,
  `ielts_requirement` varchar(20) DEFAULT NULL,
  PRIMARY KEY (`course_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Course`
--

LOCK TABLES `Course` WRITE;
/*!40000 ALTER TABLE `Course` DISABLE KEYS */;
INSERT INTO `Course` VALUES ('ANT 110','Nhân học văn hóa',4,NULL),('ART 101','Nghệ thuật trong đời sống xã hội',4,NULL),('BIO 110','Sinh học tế bào',4,NULL),('BUS 101','Quản trị kinh doanh căn bản',4,'IELTS 6.0'),('CHEM 100','Hóa đại cương',4,NULL),('CIVI 101','Lịch sử văn minh thế giới',4,NULL),('COMS 101','Kỹ năng giao tiếp',4,NULL),('CSE 100','Nhập môn công nghệ thông tin',4,NULL),('CSE 103','Lập trình và giải quyết vấn đề I',4,NULL),('CSE 104','Lập trình và giải quyết vấn đề II',4,NULL),('CSE 106','Toán rời rạc 1',4,NULL),('CSE 201','Cấu trúc dữ liệu và giải thuật',4,NULL),('CSE 202','Toán rời rạc 2',4,NULL),('CSE 203','Lập trình hướng đối tượng',4,NULL),('CSE 204','Mạng máy tính',4,NULL),('CSE 206','Kiến trúc và cấu tạo máy tính',4,NULL),('CSE 301','Cơ sở dữ liệu',4,NULL),('CSE 302','Hệ điều hành',4,NULL),('CSN 205','Mạng và truyền thông dữ liệu',4,NULL),('CSN 301','Phân tích & thiết kế hệ thống mạng',4,NULL),('CSN 302','Internet of Things',4,NULL),('CSN 303','Giới thiệu an ninh mạng',4,NULL),('CSN 304','Bảo mật máy tính',4,NULL),('CSN 305','Điện toán đám mây',4,NULL),('CSN 306','Quản trị hệ thống mạng',4,NULL),('CSN 340','Đồ án MMT & TTDL',2,NULL),('CSN 341','Thực tập tốt nghiệp',4,NULL),('CSN 401','Bảo mật mạng',4,NULL),('CSN 402','Bảo mật web',4,NULL),('CSN 403','Bảo mật mạng nâng cao',4,NULL),('CSN 404','Quản trị và định tuyến mạng',4,NULL),('CSN 405','Lập trình mạng',4,NULL),('CSN 406','Quản trị hệ thống mạng nâng cao',4,NULL),('CSN 407','Mạng cảm biến không dây',4,NULL),('CSN 408','Quản trị hệ thống dữ liệu',4,NULL),('CSN 409','Chuyên đề về mạng máy tính',4,NULL),('CSN 410','Điều tra số',4,NULL),('CSN 494','Đồ án tốt nghiệp MMT & TTDL I',2,NULL),('CSN 495','Đồ án tốt nghiệp MMT & TTDL II',4,NULL),('CSN 496','Đồ án tốt nghiệp MMT & TTDL III',4,NULL),('CSW 303','Kỹ thuật phần mềm',4,NULL),('CSW 304','Lập trình front-end',4,NULL),('CSW 306','Lập trình back-end',4,NULL),('CSW 307','Kỹ thuật yêu cầu',3,NULL),('CSW 309','Phân tích & thiết kế hệ thống thông tin',4,NULL),('CSW 310','Phân tích và thiết kế giải thuật',4,NULL),('CSW 315','Lý thuyết tính toán',4,NULL),('CSW 330','Trí tuệ nhân tạo',4,NULL),('CSW 331','Xử lý ảnh',4,NULL),('CSW 332','Máy học và ứng dụng',4,NULL),('CSW 333','Phương pháp nghiên cứu khoa học',4,NULL),('CSW 400','Thực tập tốt nghiệp KTPM',4,NULL),('CSW 405','Kiểm thử và đảm bảo chất lượng phần mềm',4,NULL),('CSW 406','Kiến trúc phần mềm',3,NULL),('CSW 430','Phát triển ứng dụng di động',4,NULL),('CSW 431','Lập trình back-end nâng cao',4,NULL),('CSW 432','Kiểm thử tự động',4,NULL),('CSW 433','Lập trình front-end nâng cao',4,NULL),('CSW 434','Phát triển ứng dụng di động nâng cao',4,NULL),('CSW 435','Quản lý dự án',4,NULL),('CSW 436','Cơ sở dữ liệu nâng cao',4,NULL),('CSW 437','Thiết kế trải nghiệm người dùng',4,NULL),('CSW 438','Phát triển phần mềm và vận hành hệ thống',4,NULL),('CSW 439','Khai thác dữ liệu',4,NULL),('CSW 440','Bảo mật phần mềm',4,NULL),('CSW 480','Đồ án tốt nghiệp KTPM I',2,NULL),('CSW 481','Đồ án tốt nghiệp KTPM II',4,NULL),('CSW 482','Đồ án tốt nghiệp KTPM III',4,NULL),('DSCI 130','Quyền riêng tư dữ liệu và công nghệ',4,NULL),('DSCI 261','Nhập môn khoa học dữ liệu sử dụng Python',4,NULL),('EBS 110','Kinh tế kỹ thuật',4,NULL),('ECE 106','Nhập môn lập trình',4,NULL),('ECO 110','Nguyên lý kinh tế học',4,NULL),('FIN 239','Tài chính cá nhân',4,'IELTS 6.0'),('HLTH 130','Nghiên cứu sáng tạo về chăm sóc sức khỏe',4,NULL),('ICPC 200','Interdisciplinary Community Project',4,'IELTS 5.5'),('IEPS 100','Tư duy kinh doanh',4,NULL),('INFO 101','Truyền thông, thông tin và xã hội',4,NULL),('INFO 106','Công nghệ số',4,NULL),('INFO 201','Tư duy tính toán',4,NULL),('IREL 101','Nhập môn quan hệ quốc tế',4,NULL),('LAWS 122','Lý luận nhà nước và pháp luật',4,NULL),('LNGS-C101','Tiếng Trung 1',4,'IELTS 6.0'),('LNGS-C102','Tiếng Trung 2',4,NULL),('LNGS-C103','Tiếng Trung 3',4,NULL),('LNGS-J101','Tiếng Nhật 1',4,'IELTS 6.0'),('LNGS-J102','Tiếng Nhật 2',4,NULL),('LNGS-J103','Tiếng Nhật 3',4,NULL),('LNGS-K101','Tiếng Hàn 1',4,'IELTS 6.0'),('LNGS-K102','Tiếng Hàn 2',4,NULL),('LNGS-K103','Tiếng Hàn 3',4,NULL),('MATH 103','Đại số tuyến tính',4,NULL),('MATH 104','Giải tích đa biến',4,NULL),('MATH 111','Giải tích I',4,NULL),('MATH 112','Giải tích II',4,NULL),('MATH 113','Giải tích III',4,NULL),('MATH 114','Giải tích IV',4,NULL),('MATH 122','Phương trình vi phân',4,NULL),('MATH 123','Tính toán kỹ thuật',3,NULL),('MGMT 291','Chuyên đề thời sự đương đại',4,NULL),('MTH 171','Toán ứng dụng trong kinh doanh',4,'IELTS 6.0'),('MUSI 110','Lý thuyết Âm nhạc',4,NULL),('MUSI 203','Âm nhạc 1',4,NULL),('MUSI 204','Âm nhạc 2',4,NULL),('MUSI 205','Âm nhạc 3',4,NULL),('PHL 255','Tư duy phản biện và sáng tạo',4,NULL),('PHYS 100','Vật lý đại cương',4,NULL),('PHYS 101','Vật lý I',4,NULL),('PHYS 102','Vật lý II',4,NULL),('PHYS 103','Vật lý III',4,NULL),('POLS 132','Tư tưởng Hồ Chí Minh',3,NULL),('POLS 133','Triết học Mác-Lê nin',4,NULL),('POLS 134','Kinh tế chính trị Mác - Lênin',3,NULL),('POLS 135','Chủ nghĩa Xã hội Khoa học',3,NULL),('POLS 136','Lịch sử ĐCS Việt Nam',3,NULL),('PSYC 110','Hạnh phúc và phúc lợi',4,NULL),('PSYC 154','Tâm lý học',4,NULL),('SOC 144','Xã hội học',4,NULL),('STAT 101','Xác suất thống kê I',4,NULL),('STAT 202','Xác suất thống kê II',4,NULL),('UNIV 101','Sự tự chủ và phát triển bản thân',4,NULL),('UNIV 111','Phát triển bền vững',4,NULL),('UNIV 112','Toàn cầu hóa',4,NULL),('UNIV 226','Thành phố và cộng đồng thông minh',4,NULL),('WRT 122','Viết luận tiếng Anh',4,NULL),('WRT 187','Kỹ năng đọc và viết học thuật',4,NULL);
/*!40000 ALTER TABLE `Course` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `CoursePrerequisite`
--

DROP TABLE IF EXISTS `CoursePrerequisite`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `CoursePrerequisite` (
  `course_code` varchar(10) NOT NULL,
  `required_code` varchar(10) NOT NULL,
  `option_group` tinyint unsigned NOT NULL,
  `kind` varchar(20) NOT NULL DEFAULT 'PREREQUISITE',
  PRIMARY KEY (`course_code`,`required_code`),
  KEY `idx_courseprerequisite_required` (`required_code`),
  CONSTRAINT `fk_courseprerequisite_course` FOREIGN KEY (`course_code`) REFERENCES `Course` (`course_code`),
  CONSTRAINT `fk_courseprerequisite_required` FOREIGN KEY (`required_code`) REFERENCES `Course` (`course_code`),
  CONSTRAINT `chk_courseprerequisite_kind` CHECK ((`kind` in (_utf8mb4'PREREQUISITE',_utf8mb4'PRIOR_STUDY'))),
  CONSTRAINT `chk_courseprerequisite_not_self` CHECK ((`course_code` <> `required_code`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `CoursePrerequisite`
--

LOCK TABLES `CoursePrerequisite` WRITE;
/*!40000 ALTER TABLE `CoursePrerequisite` DISABLE KEYS */;
INSERT INTO `CoursePrerequisite` VALUES ('CSE 103','CSE 100',1,'PREREQUISITE'),('CSE 104','CSE 103',1,'PREREQUISITE'),('CSE 106','MATH 103',1,'PREREQUISITE'),('CSE 201','CSE 104',1,'PREREQUISITE'),('CSE 202','CSE 201',1,'PREREQUISITE'),('CSE 203','CSE 104',1,'PREREQUISITE'),('CSE 204','CSE 100',1,'PREREQUISITE'),('CSE 206','CSE 100',1,'PREREQUISITE'),('CSE 301','CSE 201',1,'PREREQUISITE'),('CSE 302','CSE 206',1,'PREREQUISITE'),('CSN 205','CSE 204',1,'PREREQUISITE'),('CSN 301','CSN 205',1,'PREREQUISITE'),('CSN 302','CSE 103',1,'PREREQUISITE'),('CSN 302','CSE 204',2,'PREREQUISITE'),('CSN 303','CSE 204',1,'PREREQUISITE'),('CSN 304','CSN 303',1,'PREREQUISITE'),('CSN 305','CSE 204',1,'PREREQUISITE'),('CSN 306','CSE 302',1,'PREREQUISITE'),('CSN 306','CSN 205',2,'PREREQUISITE'),('CSN 340','CSN 301',1,'PREREQUISITE'),('CSN 340','CSN 302',2,'PREREQUISITE'),('CSN 340','CSN 303',3,'PREREQUISITE'),('CSN 341','CSN 340',1,'PREREQUISITE'),('CSN 401','CSN 303',1,'PREREQUISITE'),('CSN 402','CSN 303',1,'PREREQUISITE'),('CSN 403','CSN 401',1,'PREREQUISITE'),('CSN 404','CSN 205',1,'PREREQUISITE'),('CSN 405','CSE 103',1,'PREREQUISITE'),('CSN 405','CSN 205',2,'PREREQUISITE'),('CSN 406','CSN 306',1,'PREREQUISITE'),('CSN 407','CSN 303',1,'PREREQUISITE'),('CSN 408','CSE 301',1,'PREREQUISITE'),('CSN 408','CSN 205',2,'PREREQUISITE'),('CSN 409','CSN 205',1,'PREREQUISITE'),('CSN 410','CSN 303',1,'PREREQUISITE'),('CSN 494','CSN 341',1,'PREREQUISITE'),('CSN 495','CSN 494',1,'PREREQUISITE'),('CSN 496','CSN 495',1,'PREREQUISITE'),('CSW 303','CSE 201',1,'PREREQUISITE'),('CSW 304','CSE 201',1,'PREREQUISITE'),('CSW 306','CSE 301',1,'PREREQUISITE'),('CSW 306','CSW 304',2,'PREREQUISITE'),('CSW 307','CSW 303',1,'PREREQUISITE'),('CSW 309','CSE 301',1,'PREREQUISITE'),('CSW 309','CSW 303',2,'PREREQUISITE'),('CSW 310','CSE 202',1,'PREREQUISITE'),('CSW 315','CSE 106',2,'PREREQUISITE'),('CSW 315','CSE 201',1,'PREREQUISITE'),('CSW 330','CSE 201',1,'PREREQUISITE'),('CSW 331','CSE 201',1,'PREREQUISITE'),('CSW 332','CSE 201',1,'PREREQUISITE'),('CSW 333','CSE 103',1,'PREREQUISITE'),('CSW 400','CSW 306',1,'PREREQUISITE'),('CSW 400','CSW 309',2,'PREREQUISITE'),('CSW 405','CSW 303',1,'PREREQUISITE'),('CSW 406','CSW 303',1,'PREREQUISITE'),('CSW 430','CSE 201',1,'PREREQUISITE'),('CSW 430','CSE 203',2,'PREREQUISITE'),('CSW 431','CSW 306',1,'PREREQUISITE'),('CSW 432','CSW 405',1,'PREREQUISITE'),('CSW 433','CSW 304',1,'PREREQUISITE'),('CSW 434','CSW 430',1,'PREREQUISITE'),('CSW 436','CSE 301',1,'PREREQUISITE'),('CSW 437','CSW 304',1,'PREREQUISITE'),('CSW 438','CSW 303',1,'PREREQUISITE'),('CSW 439','CSE 201',1,'PREREQUISITE'),('CSW 440','CSE 204',1,'PREREQUISITE'),('CSW 480','CSW 306',1,'PREREQUISITE'),('CSW 480','CSW 309',2,'PREREQUISITE'),('CSW 481','CSW 480',1,'PREREQUISITE'),('CSW 482','CSW 481',1,'PREREQUISITE'),('DSCI 261','STAT 202',1,'PREREQUISITE'),('LNGS-C102','LNGS-C101',1,'PREREQUISITE'),('LNGS-C103','LNGS-C102',1,'PREREQUISITE'),('LNGS-J102','LNGS-J101',1,'PREREQUISITE'),('LNGS-J103','LNGS-J102',1,'PREREQUISITE'),('LNGS-K102','LNGS-K101',1,'PREREQUISITE'),('LNGS-K103','LNGS-K102',1,'PREREQUISITE'),('MATH 112','MATH 111',1,'PREREQUISITE'),('MATH 113','MATH 112',1,'PREREQUISITE'),('MATH 114','MATH 113',1,'PREREQUISITE'),('MATH 122','MATH 113',1,'PREREQUISITE'),('MATH 123','MATH 103',1,'PREREQUISITE'),('MATH 123','MATH 122',2,'PREREQUISITE'),('MUSI 204','MUSI 203',1,'PREREQUISITE'),('MUSI 205','MUSI 204',1,'PREREQUISITE'),('PHYS 102','PHYS 101',1,'PREREQUISITE'),('PHYS 103','PHYS 102',1,'PREREQUISITE'),('STAT 101','MATH 103',1,'PREREQUISITE'),('STAT 101','MATH 111',1,'PREREQUISITE'),('STAT 202','STAT 101',1,'PREREQUISITE');
/*!40000 ALTER TABLE `CoursePrerequisite` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Curriculum`
--

DROP TABLE IF EXISTS `Curriculum`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Curriculum` (
  `curriculum_id` int NOT NULL AUTO_INCREMENT,
  `major_id` int NOT NULL,
  `cohort` varchar(10) NOT NULL,
  `total_credits` smallint unsigned NOT NULL,
  PRIMARY KEY (`curriculum_id`),
  UNIQUE KEY `uq_curriculum_major_cohort` (`major_id`,`cohort`),
  CONSTRAINT `fk_curriculum_major` FOREIGN KEY (`major_id`) REFERENCES `Major` (`major_id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Curriculum`
--

LOCK TABLES `Curriculum` WRITE;
/*!40000 ALTER TABLE `Curriculum` DISABLE KEYS */;
INSERT INTO `Curriculum` VALUES (1,1,'K13',180),(2,2,'K13',180);
/*!40000 ALTER TABLE `Curriculum` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `CurriculumCourse`
--

DROP TABLE IF EXISTS `CurriculumCourse`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `CurriculumCourse` (
  `group_id` int NOT NULL,
  `course_code` varchar(10) NOT NULL,
  `display_order` smallint unsigned NOT NULL,
  PRIMARY KEY (`group_id`,`course_code`),
  KEY `idx_curriculumcourse_course` (`course_code`),
  CONSTRAINT `fk_curriculumcourse_course` FOREIGN KEY (`course_code`) REFERENCES `Course` (`course_code`) ON DELETE RESTRICT,
  CONSTRAINT `fk_curriculumcourse_group` FOREIGN KEY (`group_id`) REFERENCES `CurriculumGroup` (`group_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `CurriculumCourse`
--

LOCK TABLES `CurriculumCourse` WRITE;
/*!40000 ALTER TABLE `CurriculumCourse` DISABLE KEYS */;
INSERT INTO `CurriculumCourse` VALUES (1,'LAWS 122',6),(1,'POLS 132',1),(1,'POLS 133',2),(1,'POLS 134',3),(1,'POLS 135',4),(1,'POLS 136',5),(2,'ANT 110',2),(2,'BUS 101',1),(2,'CIVI 101',3),(2,'EBS 110',6),(2,'ECO 110',7),(2,'FIN 239',8),(2,'IEPS 100',9),(2,'IREL 101',10),(2,'PSYC 154',4),(2,'SOC 144',5),(3,'MATH 103',1),(3,'MATH 111',2),(3,'MATH 112',3),(3,'MATH 113',4),(3,'MATH 122',5),(3,'PHYS 101',6),(3,'PHYS 102',7),(3,'STAT 101',8),(4,'BIO 110',8),(4,'CHEM 100',7),(4,'MATH 104',1),(4,'MATH 114',2),(4,'MATH 123',3),(4,'MTH 171',4),(4,'PHYS 100',5),(4,'PHYS 103',6),(4,'STAT 202',9),(5,'DSCI 130',4),(5,'DSCI 261',5),(5,'ECE 106',6),(5,'INFO 101',2),(5,'INFO 106',1),(5,'INFO 201',3),(6,'ART 101',18),(6,'COMS 101',3),(6,'LNGS-C101',11),(6,'LNGS-C102',12),(6,'LNGS-C103',13),(6,'LNGS-J101',5),(6,'LNGS-J102',6),(6,'LNGS-J103',7),(6,'LNGS-K101',8),(6,'LNGS-K102',9),(6,'LNGS-K103',10),(6,'MUSI 110',14),(6,'MUSI 203',15),(6,'MUSI 204',16),(6,'MUSI 205',17),(6,'PHL 255',4),(6,'WRT 122',1),(6,'WRT 187',2),(7,'HLTH 130',3),(7,'ICPC 200',8),(7,'MGMT 291',1),(7,'PSYC 110',5),(7,'UNIV 101',4),(7,'UNIV 111',6),(7,'UNIV 112',7),(7,'UNIV 226',2),(8,'CSE 100',1),(8,'CSE 103',2),(8,'CSE 104',3),(8,'CSE 106',4),(8,'CSE 201',5),(8,'CSE 202',6),(8,'CSE 203',7),(8,'CSE 204',8),(8,'CSE 206',9),(8,'CSE 301',10),(8,'CSE 302',11),(8,'CSW 315',12),(9,'CSW 303',1),(9,'CSW 304',2),(9,'CSW 306',3),(9,'CSW 307',4),(9,'CSW 309',5),(9,'CSW 400',8),(9,'CSW 405',6),(9,'CSW 406',7),(10,'CSW 430',1),(10,'CSW 434',2),(11,'CSW 433',1),(11,'CSW 437',2),(12,'CSW 431',2),(12,'CSW 436',1),(13,'CSN 305',1),(13,'CSW 310',2),(13,'CSW 330',3),(13,'CSW 331',4),(13,'CSW 332',5),(13,'CSW 333',6),(13,'CSW 432',7),(13,'CSW 435',8),(13,'CSW 438',9),(13,'CSW 439',10),(13,'CSW 440',11),(14,'CSW 480',1),(14,'CSW 481',2),(14,'CSW 482',3),(15,'LAWS 122',6),(15,'POLS 132',1),(15,'POLS 133',2),(15,'POLS 134',3),(15,'POLS 135',4),(15,'POLS 136',5),(16,'ANT 110',2),(16,'BUS 101',1),(16,'CIVI 101',3),(16,'EBS 110',6),(16,'ECO 110',7),(16,'FIN 239',8),(16,'IEPS 100',9),(16,'IREL 101',10),(16,'PSYC 154',4),(16,'SOC 144',5),(17,'MATH 103',1),(17,'MATH 111',2),(17,'MATH 112',3),(17,'PHYS 100',4),(17,'STAT 101',5),(18,'COMS 101',1),(19,'ART 101',17),(19,'LNGS-C101',10),(19,'LNGS-C102',11),(19,'LNGS-C103',12),(19,'LNGS-J101',4),(19,'LNGS-J102',5),(19,'LNGS-J103',6),(19,'LNGS-K101',7),(19,'LNGS-K102',8),(19,'LNGS-K103',9),(19,'MUSI 110',13),(19,'MUSI 203',14),(19,'MUSI 204',15),(19,'MUSI 205',16),(19,'PHL 255',3),(19,'WRT 122',1),(19,'WRT 187',2),(20,'DSCI 130',4),(20,'DSCI 261',5),(20,'ECE 106',6),(20,'INFO 101',2),(20,'INFO 106',1),(20,'INFO 201',3),(21,'HLTH 130',3),(21,'ICPC 200',8),(21,'MGMT 291',1),(21,'PSYC 110',5),(21,'UNIV 101',4),(21,'UNIV 111',6),(21,'UNIV 112',7),(21,'UNIV 226',2),(22,'CSE 100',1),(22,'CSE 103',2),(22,'CSE 104',3),(22,'CSE 106',4),(22,'CSE 201',5),(22,'CSE 203',6),(22,'CSE 204',7),(22,'CSE 206',8),(22,'CSE 301',9),(22,'CSE 302',10),(23,'CSN 205',1),(23,'CSN 301',2),(23,'CSN 302',3),(23,'CSN 303',4),(23,'CSN 304',5),(23,'CSN 305',6),(23,'CSN 306',7),(23,'CSN 340',8),(23,'CSN 341',9),(23,'CSN 401',10),(23,'CSW 304',11),(23,'CSW 435',12),(24,'CSN 404',1),(24,'CSN 406',2),(25,'CSN 402',1),(25,'CSN 403',2),(25,'CSN 405',4),(25,'CSN 407',3),(25,'CSN 408',6),(25,'CSN 409',7),(25,'CSN 410',8),(25,'CSW 303',9),(25,'CSW 306',10),(25,'CSW 330',5),(25,'CSW 332',11),(25,'CSW 430',12),(26,'CSN 494',1),(26,'CSN 495',2),(26,'CSN 496',3);
/*!40000 ALTER TABLE `CurriculumCourse` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `CurriculumGroup`
--

DROP TABLE IF EXISTS `CurriculumGroup`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `CurriculumGroup` (
  `group_id` int NOT NULL AUTO_INCREMENT,
  `curriculum_id` int NOT NULL,
  `block` varchar(100) NOT NULL,
  `group_name` varchar(100) NOT NULL,
  `is_elective` tinyint(1) NOT NULL,
  `min_credits` smallint unsigned DEFAULT NULL,
  `display_order` smallint unsigned NOT NULL,
  `rule_note` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`group_id`),
  UNIQUE KEY `uq_curriculumgroup_natural` (`curriculum_id`,`block`,`group_name`,`is_elective`),
  CONSTRAINT `fk_curriculumgroup_curriculum` FOREIGN KEY (`curriculum_id`) REFERENCES `Curriculum` (`curriculum_id`)
) ENGINE=InnoDB AUTO_INCREMENT=53 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `CurriculumGroup`
--

LOCK TABLES `CurriculumGroup` WRITE;
/*!40000 ALTER TABLE `CurriculumGroup` DISABLE KEYS */;
INSERT INTO `CurriculumGroup` VALUES (1,1,'GENERAL EDUCATION PROGRAM','1. Political theory and laws',0,NULL,1,NULL),(2,1,'GENERAL EDUCATION PROGRAM','2. Social and behavioral sciences',1,4,2,NULL),(3,1,'GENERAL EDUCATION PROGRAM','3. Natural sciences and quantitative reasoning',0,NULL,3,NULL),(4,1,'GENERAL EDUCATION PROGRAM','3. Natural sciences and quantitative reasoning',1,8,4,NULL),(5,1,'GENERAL EDUCATION PROGRAM','4. Digital literacy',1,4,5,NULL),(6,1,'GENERAL EDUCATION PROGRAM','5. Communications, languages and arts',1,4,6,'* là các môn học tự chọn mà SV phải học đủ các môn trong nhóm mới được tính tín chỉ tích lũy'),(7,1,'GENERAL EDUCATION PROGRAM','6. University studies',1,4,7,NULL),(8,1,'ADVANCED PROGRAM','Foundation Core',0,NULL,8,NULL),(9,1,'ADVANCED PROGRAM','Advanced CIT core',0,NULL,9,NULL),(10,1,'ADVANCED PROGRAM','Group 1 Mobile Application Development',1,NULL,10,'Electives Choose at least 16 credits with a least 1 group 1,2 and 3'),(11,1,'ADVANCED PROGRAM','Group 2 Front-end Development',1,NULL,11,'Electives Choose at least 16 credits with a least 1 group 1,2 and 3'),(12,1,'ADVANCED PROGRAM','Group 3 Back-end Developmen',1,NULL,12,'Electives Choose at least 16 credits with a least 1 group 1,2 and 3'),(13,1,'ADVANCED PROGRAM','Group 4',1,NULL,13,'Electives Choose at least 16 credits with a least 1 group 1,2 and 3'),(14,1,'ADVANCED PROGRAM','Capstone Project - 10 Credits',0,NULL,14,NULL),(15,2,'GENERAL EDUCATION PROGRAM','1. Political theory and laws',0,NULL,1,NULL),(16,2,'GENERAL EDUCATION PROGRAM','2. Social and behavioral sciences',1,8,2,NULL),(17,2,'GENERAL EDUCATION PROGRAM','3. Natural sciences and quantitative reasoning',0,NULL,3,NULL),(18,2,'GENERAL EDUCATION PROGRAM','4. Communications, languages and arts',0,NULL,4,NULL),(19,2,'GENERAL EDUCATION PROGRAM','4. Communications, languages and arts',1,4,5,'* là các môn học tự chọn mà SV phải học đủ các môn trong nhóm mới được tính tín chỉ tích lũy'),(20,2,'GENERAL EDUCATION PROGRAM','5. Digital literacy',1,4,6,NULL),(21,2,'GENERAL EDUCATION PROGRAM','6. University studies',1,4,7,NULL),(22,2,'ADVANCED PROGRAM','Foundation Core',0,NULL,8,NULL),(23,2,'ADVANCED PROGRAM','Advanced CIT Core',0,NULL,9,NULL),(24,2,'ADVANCED PROGRAM','Concentration: Quản trị Mạng máy tính và truyền thông',0,NULL,10,NULL),(25,2,'ADVANCED PROGRAM','Concentration: Quản trị Mạng máy tính và truyền thông',1,12,11,NULL),(26,2,'ADVANCED PROGRAM','Capstone Project - 10 Credits',0,NULL,12,NULL);
/*!40000 ALTER TABLE `CurriculumGroup` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Department`
--

DROP TABLE IF EXISTS `Department`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Department` (
  `department_id` int NOT NULL AUTO_INCREMENT,
  `department_code` varchar(10) NOT NULL,
  `department_name` varchar(100) NOT NULL,
  PRIMARY KEY (`department_id`),
  UNIQUE KEY `department_code` (`department_code`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Department`
--

LOCK TABLES `Department` WRITE;
/*!40000 ALTER TABLE `Department` DISABLE KEYS */;
INSERT INTO `Department` VALUES (1,'CIT','School of Computing and Information Technology'),(2,'SET','School of Engineering'),(3,'BBS','Becamex Business School'),(4,'SNS','School of Health Sciences');
/*!40000 ALTER TABLE `Department` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Lecturer`
--

DROP TABLE IF EXISTS `Lecturer`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Lecturer` (
  `lecturer_id` int NOT NULL AUTO_INCREMENT,
  `major_id` int NOT NULL,
  `lecturer_name` varchar(255) NOT NULL,
  `email` varchar(255) NOT NULL,
  `phone_number` varchar(15) DEFAULT NULL,
  PRIMARY KEY (`lecturer_id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `lecturer_id` (`lecturer_id`,`major_id`),
  KEY `major_id` (`major_id`),
  CONSTRAINT `Lecturer_ibfk_1` FOREIGN KEY (`major_id`) REFERENCES `Major` (`major_id`),
  CONSTRAINT `Lecturer_chk_1` CHECK ((`email` like _utf8mb4'%@eiu.edu.vn'))
) ENGINE=InnoDB AUTO_INCREMENT=24 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Lecturer`
--

LOCK TABLES `Lecturer` WRITE;
/*!40000 ALTER TABLE `Lecturer` DISABLE KEYS */;
INSERT INTO `Lecturer` VALUES (1,2,'Huỳnh Tấn Phước','phuoc.huynh@eiu.edu.vn','0909383432'),(2,2,'Phan Văn Vinh','vinh.phan@eiu.edu.vn','0918491753'),(3,2,'Nguyễn Ngọc Thanh','thanh.nguyenngoc@eiu.edu.vn',''),(4,2,'Nguyễn Đức Tiến','tien.nguyenduc@eiu.edu.vn','0969343606'),(5,2,'Nguyễn Thị Ngọc Phim','phim.nguyen@eiu.edu.vn',''),(6,1,'Phạm Đại Xuân','xuan.phamdai@eiu.edu.vn','0909156924'),(7,1,'Hà Minh Ngọc','ngoc.ha@eiu.edu.vn','0908003888'),(8,1,'Đặng Phạm Hữu Thảo','thao.dang@eiu.edu.vn',''),(9,1,'Trần Văn Tài','tai.tran@eiu.edu.vn',''),(10,1,'Tất Quảng Phát','phat.tat@eiu.edu.vn',''),(11,1,'Nguyễn Thành Đại','dai.nguyen@eiu.edu.vn',''),(12,1,'Ung Văn Giàu','giau.ung@eiu.edu.vn',''),(13,1,'Nguyễn Hải Vĩnh Cường','cuong.nguyenhaivinh@eiu.edu.vn',''),(14,1,'Nguyễn Mạnh Phúc','phuc.nguyenmanh@eiu.edu.vn',''),(15,1,'Nguyễn Xuân Cường','cuong.nguyenxuan@eiu.edu.vn','0382453914'),(16,1,'Narayan Chandra Debnath','narayan.debnath@eiu.edu.vn',''),(17,1,'Trần Thị Như Quỳnh','quynh.tran@eiu.edu.vn','0967521271'),(18,1,'Nguyễn Tiến Tuấn Khiêm','khiem.nguyen@eiu.edu.vn','0333845452'),(19,1,'Cao Khắc Ngọc Lân','lan.cao@eiu.edu.vn','0828727594'),(20,1,'Đỗ Đặng Thanh Huy','huy.do@eiu.edu.vn','0896123044'),(21,1,'Anirban Mitra','anirban.mitra@eiu.edu.vn',''),(22,1,'Soumen Banerjee','soumen.banerjee@eiu.edu.vn',''),(23,1,'Đỗ Thị Thuỷ Phương','phuong.do@eiu.edu.vn','0886202289');
/*!40000 ALTER TABLE `Lecturer` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `LecturerProject`
--

DROP TABLE IF EXISTS `LecturerProject`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `LecturerProject` (
  `lecturer_id` int NOT NULL,
  `project_id` int NOT NULL,
  `major_id` int NOT NULL,
  PRIMARY KEY (`lecturer_id`,`project_id`),
  KEY `lecturer_id` (`lecturer_id`,`major_id`),
  KEY `project_id` (`project_id`,`major_id`),
  CONSTRAINT `LecturerProject_ibfk_1` FOREIGN KEY (`lecturer_id`, `major_id`) REFERENCES `Lecturer` (`lecturer_id`, `major_id`),
  CONSTRAINT `LecturerProject_ibfk_2` FOREIGN KEY (`project_id`, `major_id`) REFERENCES `Project` (`project_id`, `major_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `LecturerProject`
--

LOCK TABLES `LecturerProject` WRITE;
/*!40000 ALTER TABLE `LecturerProject` DISABLE KEYS */;
INSERT INTO `LecturerProject` VALUES (1,1,2),(1,2,2),(1,3,2),(1,4,2),(1,5,2),(2,1,2),(2,2,2),(2,3,2),(2,4,2),(2,5,2),(3,1,2),(3,2,2),(3,3,2),(3,4,2),(3,5,2),(4,1,2),(4,2,2),(4,3,2),(4,4,2),(4,5,2),(5,1,2),(5,2,2),(5,3,2),(5,4,2),(5,5,2),(6,6,1),(6,7,1),(6,8,1),(6,9,1),(7,6,1),(7,7,1),(7,8,1),(7,9,1),(8,6,1),(8,7,1),(8,8,1),(8,9,1),(9,6,1),(9,7,1),(9,8,1),(9,9,1),(10,6,1),(10,7,1),(10,8,1),(10,9,1),(11,6,1),(11,7,1),(11,8,1),(11,9,1),(12,6,1),(12,7,1),(12,8,1),(12,9,1),(13,6,1),(13,7,1),(13,8,1),(13,9,1),(14,6,1),(14,7,1),(14,8,1),(14,9,1),(15,6,1),(15,7,1),(15,8,1),(15,9,1),(16,6,1),(16,7,1),(16,8,1),(16,9,1),(17,6,1),(17,7,1),(17,8,1),(17,9,1),(18,6,1),(18,7,1),(18,8,1),(18,9,1),(19,6,1),(19,7,1),(19,8,1),(19,9,1),(20,6,1),(20,7,1),(20,8,1),(20,9,1),(21,6,1),(21,7,1),(21,8,1),(21,9,1),(22,6,1),(22,7,1),(22,8,1),(22,9,1),(23,6,1),(23,7,1),(23,8,1),(23,9,1);
/*!40000 ALTER TABLE `LecturerProject` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `LecturerResearch`
--

DROP TABLE IF EXISTS `LecturerResearch`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `LecturerResearch` (
  `lecturer_id` int NOT NULL,
  `research_id` int NOT NULL,
  PRIMARY KEY (`lecturer_id`,`research_id`),
  KEY `research_id` (`research_id`),
  CONSTRAINT `LecturerResearch_ibfk_1` FOREIGN KEY (`lecturer_id`) REFERENCES `Lecturer` (`lecturer_id`),
  CONSTRAINT `LecturerResearch_ibfk_2` FOREIGN KEY (`research_id`) REFERENCES `ResearchArea` (`research_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `LecturerResearch`
--

LOCK TABLES `LecturerResearch` WRITE;
/*!40000 ALTER TABLE `LecturerResearch` DISABLE KEYS */;
INSERT INTO `LecturerResearch` VALUES (1,1),(3,1),(5,1),(1,2),(2,3),(4,3),(5,3),(2,4),(4,4),(3,5),(3,6),(6,7),(13,7),(18,7),(6,8),(22,8),(6,9),(8,9),(18,9),(22,9),(6,10),(2,11),(13,11),(16,11),(18,11),(19,11),(22,11),(13,12),(18,13),(19,13),(22,13),(23,14),(16,15),(4,16),(8,16),(9,16),(10,16),(12,16),(14,16),(17,16),(20,16),(6,17),(11,18),(11,19),(13,19),(15,19),(19,19),(4,20),(7,20),(14,20),(15,20),(7,21),(14,21),(15,21),(19,21),(13,22),(13,23),(7,24),(16,24),(15,25),(17,25),(15,26),(17,26),(19,26),(19,27),(16,28),(18,29),(18,30),(18,31),(19,32),(19,33),(21,34),(21,35),(21,36),(21,37);
/*!40000 ALTER TABLE `LecturerResearch` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Major`
--

DROP TABLE IF EXISTS `Major`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Major` (
  `major_id` int NOT NULL AUTO_INCREMENT,
  `major_name` varchar(100) NOT NULL,
  `department_id` int NOT NULL,
  PRIMARY KEY (`major_id`),
  UNIQUE KEY `department_id` (`department_id`,`major_name`),
  CONSTRAINT `Major_ibfk_1` FOREIGN KEY (`department_id`) REFERENCES `Department` (`department_id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Major`
--

LOCK TABLES `Major` WRITE;
/*!40000 ALTER TABLE `Major` DISABLE KEYS */;
INSERT INTO `Major` VALUES (2,'Data communications and Computer Networks',1),(1,'Software Engineering',1);
/*!40000 ALTER TABLE `Major` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Project`
--

DROP TABLE IF EXISTS `Project`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Project` (
  `project_id` int NOT NULL AUTO_INCREMENT,
  `project_code` varchar(10) NOT NULL,
  `project_name` varchar(100) NOT NULL,
  `major_id` int NOT NULL,
  PRIMARY KEY (`project_id`),
  UNIQUE KEY `project_code` (`project_code`),
  UNIQUE KEY `project_code_2` (`project_code`,`major_id`),
  UNIQUE KEY `uq_project_major` (`project_id`,`major_id`),
  KEY `major_id` (`major_id`),
  CONSTRAINT `fk_project_course` FOREIGN KEY (`project_code`) REFERENCES `Course` (`course_code`),
  CONSTRAINT `Project_ibfk_1` FOREIGN KEY (`major_id`) REFERENCES `Major` (`major_id`)
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Project`
--

LOCK TABLES `Project` WRITE;
/*!40000 ALTER TABLE `Project` DISABLE KEYS */;
INSERT INTO `Project` VALUES (1,'CSN 340','CNDC Project',2),(2,'CSN 341','Internship',2),(3,'CSN 494','Capstone project 1',2),(4,'CSN 495','Capstone project 2',2),(5,'CSN 496','Capstone project 3',2),(6,'CSW 400','Internship',1),(7,'CSW 480','Capstone project 1',1),(8,'CSW 481','Capstone project 2',1),(9,'CSW 482','Capstone project 3',1);
/*!40000 ALTER TABLE `Project` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `ResearchArea`
--

DROP TABLE IF EXISTS `ResearchArea`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `ResearchArea` (
  `research_id` int NOT NULL AUTO_INCREMENT,
  `research_name` varchar(100) NOT NULL,
  PRIMARY KEY (`research_id`),
  UNIQUE KEY `research_name` (`research_name`)
) ENGINE=InnoDB AUTO_INCREMENT=38 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `ResearchArea`
--

LOCK TABLES `ResearchArea` WRITE;
/*!40000 ALTER TABLE `ResearchArea` DISABLE KEYS */;
INSERT INTO `ResearchArea` VALUES (16,'Application Development'),(11,'Artificial Intelligence'),(1,'Computer Networks'),(7,'Computer Vision'),(29,'Control Systems'),(6,'Cyber Security'),(25,'Data Analytics'),(28,'Data Management'),(27,'Data Science'),(26,'Data Visualisation'),(13,'Deep Learning'),(23,'Game Development'),(37,'Human Behavior Analysis'),(8,'Image Processing'),(3,'Internet of Things (IoT)'),(18,'Java Desktop Applications'),(17,'Java Software Development'),(35,'Knowledge Graph'),(36,'Knowledge Management'),(9,'Machine Learning'),(22,'Mobile Application Development'),(12,'Natural Language Processing'),(2,'Network Security'),(10,'Pattern Recognition'),(31,'Power Electronics'),(30,'Robotics'),(34,'Social Network Analysis'),(14,'Software Development'),(15,'Software Engineering'),(24,'Software Testing'),(33,'Speech-to-Text (STT)'),(5,'System Administration'),(32,'Text-to-Speech (TTS)'),(21,'Web Back-end'),(19,'Web Development'),(20,'Web Front-end'),(4,'Wireless Sensor Networks');
/*!40000 ALTER TABLE `ResearchArea` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-11-19 15:21:21

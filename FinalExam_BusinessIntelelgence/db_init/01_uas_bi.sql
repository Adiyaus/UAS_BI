-- phpMyAdmin SQL Dump
-- version 5.2.1
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1
-- Waktu pembuatan: 21 Des 2025 pada 09.51
-- Versi server: 10.4.32-MariaDB
-- Versi PHP: 8.2.12

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- Database: `uas_bi`
--
CREATE DATABASE IF NOT EXISTS `uas_bi` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE `uas_bi`;

-- --------------------------------------------------------

--
-- Struktur dari tabel `course_status`
--

CREATE TABLE `course_status` (
  `id` int(11) NOT NULL,
  `nama_matkul` varchar(100) NOT NULL,
  `max_absen` int(11) DEFAULT 3,
  `total_bolos` int(11) DEFAULT 0,
  `status_aman` varchar(20) GENERATED ALWAYS AS (case when `max_absen` - `total_bolos` <= 0 then 'CRITICAL (0 Sisa)' when `max_absen` - `total_bolos` = 1 then 'WARNING (1 Sisa)' else 'SAFE' end) STORED,
  `last_updated` timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data untuk tabel `course_status`
--

INSERT INTO `course_status` (`id`, `nama_matkul`, `max_absen`, `total_bolos`, `last_updated`) VALUES
(1, 'Pemrograman Dasar', 3, 2, '2025-12-16 07:15:46'),
(2, 'Aljabar Linear', 3, 0, '2025-12-16 05:33:14'),
(3, 'Praktikum Pemrograman Dasar', 3, 0, '2025-12-16 05:33:14'),
(4, 'Pengantar Lingkungan Lahan Basah', 3, 0, '2025-12-16 05:33:14'),
(5, 'Bahasa Inggris', 3, 2, '2025-12-16 13:09:33'),
(6, 'Kalkulus', 3, 3, '2025-12-17 02:14:07'),
(7, 'Berpikir Komputasional', 3, 0, '2025-12-16 05:33:14'),
(8, 'Arsitektur dan Organisasi Komputer', 3, 1, '2025-12-16 12:29:03');

-- --------------------------------------------------------

--
-- Struktur dari tabel `riwayat_bolos`
--

CREATE TABLE `riwayat_bolos` (
  `id` int(11) NOT NULL,
  `nama_matkul` varchar(100) DEFAULT NULL,
  `semester` int(11) DEFAULT NULL,
  `pertemuan_ke` int(11) DEFAULT NULL,
  `tanggal_input` timestamp NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Indexes for dumped tables
--

--
-- Indeks untuk tabel `course_status`
--
ALTER TABLE `course_status`
  ADD PRIMARY KEY (`id`);

--
-- Indeks untuk tabel `riwayat_bolos`
--
ALTER TABLE `riwayat_bolos`
  ADD PRIMARY KEY (`id`);

--
-- AUTO_INCREMENT untuk tabel yang dibuang
--

--
-- AUTO_INCREMENT untuk tabel `course_status`
--
ALTER TABLE `course_status`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=9;

--
-- AUTO_INCREMENT untuk tabel `riwayat_bolos`
--
ALTER TABLE `riwayat_bolos`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;

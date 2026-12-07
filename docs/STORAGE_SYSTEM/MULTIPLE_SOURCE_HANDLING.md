# Multiple Source Handling (`MULTIPLE_SOURCE_HANDLING.md`)

| Skenario Sumber | Resolusi Direktori Output |
|---|---|
| **Single Image** | Folder tempat citra berada (`path.parent`). |
| **Video / SER** | Folder tempat file video/SER berada (bukan folder temp decoding). |
| **Folder Sequence** | Folder sequence tersebut. |
| **Multiple Images (1 folder sama)** | Folder bersama tersebut. |
| **Multiple Images (beberapa subfolder dalam 1 folder observasi)** | *Common parent directory* yang valid dan spesifik. |
| **Multiple Images (lintas drive / common parent = root `C:\` atau `C:\Users`)** | `needs_user_directory_choice = True`; sistem **tidak pernah** memilih `C:\` otomatis dan meminta pengguna memilih folder tujuan satu kali. |

## Isolasi Background Worker

Setiap pekerjaan latar belakang menyimpan snapshot imutabel `SourceContext` pada saat pekerjaan dimulai. Jika pengguna membuka berkas baru di folder lain sebelum pekerjaan selesai, hasil pekerjaan lama tetap diarahkan ke folder sumber asalnya.

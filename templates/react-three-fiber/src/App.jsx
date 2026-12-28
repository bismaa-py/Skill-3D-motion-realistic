import Stage from './Stage.jsx';

export default function App() {
  return (
    <>
      <img className="poster" src={`${import.meta.env.BASE_URL}poster.jpg`} alt="" />
      <Stage label="Model 3D botol parfum. Geser mendatar, atau tekan panah kiri dan kanan, untuk memutarnya." />
      <main>
        <section data-shot="depan"><div className="teks"><h1>Eau de parfum</h1><p>100 ml, dalam botol kaca setinggi 118 mm.</p></div></section>
        <section data-shot="tutup" className="atas"><div className="teks"><h2>Tutup berlapis emas</h2><p>Diameter 30 mm, tinggi 28 mm. Rusuk atasnya dibulatkan tipis, cukup untuk menangkap satu garis cahaya.</p></div></section>
        <section data-shot="kaca"><div className="teks"><h2>Dasar kaca 16,6 mm</h2><p>Botol ini memakai 250 gram kaca bening. Warna cairannya memekat di jalur yang lebih tebal, seperti pada botol asli.</p></div></section>
        <section data-shot="utuh"><div className="teks"><h2>Lihat dari sisi mana pun</h2><p>Geser botolnya ke kiri atau ke kanan untuk memutarnya.</p></div></section>
      </main>
    </>
  );
}

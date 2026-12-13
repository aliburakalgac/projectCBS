// ============================================================================
// BSM419 / CME434 Coğrafi Bilgi Sistemleri — Final Projesi
// Google Earth Engine (GEE) Sentinel-2 RGB + 9 Uzaktan Algılama Katmanı Export
// ============================================================================
// KULLANIM:
// 1. https://code.earthengine.google.com/ adresini açın.
// 2. Aşağıdaki DISTRICT_NAME ve UTM_EPSG değişkenlerini seçtiğiniz ilçeye göre ayarlayın.
// 3. "Run" butonuna basın, Console'daki görüntü tarihlerini not edin.
// 4. Sağdaki "Tasks" sekmesinden tüm export görevlerini "RUN" diyerek Google Drive'a indirin.
// 5. İnen .tif dosyalarını bilgisayarınızda `cbsProje/data/rasters/` klasörüne kopyalayın.
// ============================================================================

// --- 1. KULLANICI AYARLARI (Sadece bu 3 satırı değiştirin) ---
var DISTRICT_NAME = 'Safranbolu';     // Örn: 'Safranbolu', 'Serdivan', 'Basiskele', 'Corlu'
var UTM_EPSG = 'EPSG:32636';          // 27-30E: EPSG:32635 | 30-36E: EPSG:32636 | 36-42E: EPSG:32637
var DRIVE_FOLDER = 'CBS_Final_Rasters';

// prepare_final.py inserts the same local OSM boundary used by the analysis.
var STUDY_BOUNDARY = null; // Replaced in the generated Code Editor script.
if (!STUDY_BOUNDARY) {
  throw new Error('Önce python scripts/prepare_final.py gee komutuyla üretilen JS dosyasını açın.');
}
var roi = ee.Geometry(STUDY_BOUNDARY, 'EPSG:4326', false);
Map.centerObject(roi, 11);
Map.addLayer(roi, {color: 'red'}, 'Çalışma Alanı Sınırı');

// --- 3. GÜNCEL SENTINEL-2 SR GÖRÜNTÜSÜ (RGB + NDVI + NDBI + MNDWI) ---
var s2Start = '2026-06-01';
var s2End   = '2026-11-26';

function maskS2clouds(image) {
  var qa = image.select('QA60');
  var cloudBitMask = 1 << 10;
  var cirrusBitMask = 1 << 11;
  var mask = qa.bitwiseAnd(cloudBitMask).eq(0)
    .and(qa.bitwiseAnd(cirrusBitMask).eq(0));
  return image.updateMask(mask).divide(10000)
    .copyProperties(image, ['system:time_start']);
}

var s2Col = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(roi)
  .filterDate(s2Start, s2End)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 15))
  .map(maskS2clouds);

print('Kullanılan Sentinel-2 Sahne Sayısı:', s2Col.size());
if (!s2Col.size().getInfo()) {
  throw new Error('Seçilen alan ve tarih aralığında uygun Sentinel-2 sahnesi bulunamadı.');
}
var s2Dates = s2Col.aggregate_array('system:time_start').map(function(t) {
  return ee.Date(t).format('YYYY-MM-dd');
});
print('Sentinel-2 Görüntü Tarihleri (Rapora Kaydedin!):', s2Dates);

var s2Median = s2Col.median().setDefaultProjection(UTM_EPSG, null, 20).clip(roi);

// Görselleştirme: Güncel Sentinel-2 RGB
var rgbVis = {bands: ['B4', 'B3', 'B2'], min: 0.0, max: 0.3};
Map.addLayer(s2Median, rgbVis, 'Sentinel-2 RGB (' + s2Start + ' / ' + s2End + ')');

// Spektral İndeksler
var ndvi  = s2Median.normalizedDifference(['B8', 'B4']).rename('ndvi');
var ndbi  = s2Median.normalizedDifference(['B11', 'B8']).rename('ndbi');
var mndwi = s2Median.normalizedDifference(['B3', 'B11']).rename('mndwi');

// --- 4. ÇEVRESEL ORTALAMA (Yönerge: "her noktanın çevresindeki ortalama") ---
// 150m ve 250m dairesel komşuluk ortalaması ile yerel .tif'ten tek piksel okuma
// anında çevresel ortalamayı verir (Web CBS'de sıfır dış API ile çalışır!).
var kernel150 = ee.Kernel.circle({radius: 150, units: 'meters'});
var kernel250 = ee.Kernel.circle({radius: 250, units: 'meters'});

var ndviMean  = ndvi.reduceNeighborhood({reducer: ee.Reducer.mean(), kernel: kernel150}).toFloat();
var ndbiMean  = ndbi.reduceNeighborhood({reducer: ee.Reducer.mean(), kernel: kernel150}).toFloat();
var mndwiMean = mndwi.reduceNeighborhood({reducer: ee.Reducer.mean(), kernel: kernel150}).toFloat();

// --- 5. VIIRS GECE IŞIKLARI ---
var viirs = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG')
  .filterBounds(roi)
  .filterDate('2025-01-01', '2026-11-01')
  .select('avg_rad')
  .median()
  .clip(roi)
  .toFloat();

// --- 6. YÜKSEKLİK (DEM) VE EĞİM (SLOPE) ---
var demCollection = ee.ImageCollection('COPERNICUS/DEM/GLO30')
  .filterBounds(roi).select('DEM');
var demProjection = ee.Image(demCollection.first()).projection();
var dem = demCollection.mosaic().setDefaultProjection(demProjection).toFloat();
var slope = ee.Terrain.slope(dem).clip(roi).toFloat();

// --- 7. ARAZİ ÖRTÜSÜ VE YAPILAŞMIŞ ALAN PAYI (ESA WorldCover v200) ---
var worldcover = ee.Image(ee.ImageCollection('ESA/WorldCover/v200').first()).select('Map').clip(roi);
var landcoverMode = worldcover.reduceNeighborhood({
  reducer: ee.Reducer.mode(),
  kernel: kernel150
}).toInt16();

var builtMask = worldcover.eq(50).toFloat(); // Sınıf 50 = Built-up (Yapılaşmış alan)
var builtupRatio = builtMask.reduceNeighborhood({
  reducer: ee.Reducer.mean(),
  kernel: kernel250
}).toFloat();

// --- 8. YAPILAŞMA DEĞİŞİMİ (Dynamic World: 2025-2026 vs 2020) ---
var dw2020 = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
  .filterBounds(roi).filterDate('2020-01-01', '2020-12-31')
  .select('built').mean().clip(roi);
var dwRecent = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1')
  .filterBounds(roi).filterDate('2025-06-01', '2026-11-01')
  .select('built').mean().clip(roi);
var builtupChange = dwRecent.subtract(dw2020).setDefaultProjection(UTM_EPSG, null, 30)
  .reduceNeighborhood({reducer: ee.Reducer.mean(), kernel: kernel250})
  .toFloat();

// --- 9. GOOGLE DRIVE'A 30m UTM GeoTIFF EXPORT GÖREVLERİ ---
function exportLayer(img, name, scale) {
  Export.image.toDrive({
    image: img.unmask(scale === 10 ? 0 : -9999, false),
    description: name,
    folder: DRIVE_FOLDER,
    fileNamePrefix: name,
    region: roi,
    crs: UTM_EPSG,
    crsTransform: [scale, 0, 0, 0, -scale, 0],
    maxPixels: 1e10,
    fileFormat: 'GeoTIFF',
    formatOptions: {cloudOptimized: true, noData: scale === 10 ? 0 : -9999}
  });
}

// Görsel harita için Sentinel-2 RGB (8-bit uint görsel)
var s2RgbExport = s2Median.select(['B4', 'B3', 'B2'])
  .visualize({min: 0.0, max: 0.3})
  .clip(roi);
exportLayer(s2RgbExport, 's2_rgb_10m', 10);

// 9 Uzaktan Algılama Öznitelik Katmanı (Ortak 30m UTM ızgarası)
exportLayer(ndviMean,      'ndvi_mean_150m', 30);
exportLayer(ndbiMean,      'ndbi_mean_150m', 30);
exportLayer(mndwiMean,     'mndwi_mean_150m', 30);
exportLayer(viirs,         'viirs_nightlights', 30);
exportLayer(dem,           'elevation_30m', 30);
exportLayer(slope,         'slope_deg_30m', 30);
exportLayer(landcoverMode, 'landcover_mode_150m', 30);
exportLayer(builtupRatio,  'builtup_ratio_250m', 30);
exportLayer(builtupChange, 'builtup_change_2020_2026', 30);

print('TÜM EXPORT GÖREVLERİ HAZIR! Sağdaki "Tasks" sekmesinden RUN butonlarına basın.');

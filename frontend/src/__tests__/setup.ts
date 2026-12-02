import "@testing-library/jest-dom/vitest";

import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

// Vitest `globals` kapalıyken Testing Library otomatik temizlik yapmaz; DOM testler arasında taşar.
afterEach(() => {
  cleanup();
});

// Paralel çalışmada bir dosyanın ilk render'ı (soğuk modül yükleme) varsayılan 1 sn'yi aşabiliyor;
// gerçek bir hata 3 sn'de de yakalanır.
configure({ asyncUtilTimeout: 3000 });

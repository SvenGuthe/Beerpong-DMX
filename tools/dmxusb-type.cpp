// Sets the QLC+ DMX USB interface type for one serial number (same as the "DMX USB" plugin dialog).
// Usage: dmxusb-type <serial> <type>   (type 0 = Pro RX/TX, 1 = Open TX, ...)
#include <QCoreApplication>
#include <QSettings>
#include <QTextStream>
int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    QCoreApplication::setOrganizationName("qlcplus");
    QCoreApplication::setApplicationName("Q Light Controller Plus");
    QSettings s;
    QVariantMap map = s.value("qlcftdi/typemap").toMap();
    if (argc == 3) map[QString(argv[1])] = QString(argv[2]).toInt();
    s.setValue("qlcftdi/typemap", map);
    s.sync();
    QTextStream out(stdout);
    for (auto it = map.cbegin(); it != map.cend(); ++it) out << it.key() << " = " << it.value().toInt() << "\n";
    out << s.fileName() << "\n";
    return 0;
}

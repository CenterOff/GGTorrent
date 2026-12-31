from PySide6.QtCore import (
    QCoreApplication,
    QDate,
    QDateTime,
    QLocale,
    QMetaObject,
    QObject,
    QPoint,
    QRect,
    QSize,
    QTime,
    QUrl,
    Qt,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QCursor,
    QFont,
    QFontDatabase,
    QGradient,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPalette,
    QPixmap,
    QRadialGradient,
    QTransform,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


class Ui_Inspector(object):
    def setupUi(self, Inspector):
        if not Inspector.objectName():
            Inspector.setObjectName("Inspector")
        Inspector.resize(1160, 182)
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(Inspector.sizePolicy().hasHeightForWidth())
        Inspector.setSizePolicy(sizePolicy)
        self.sheet = QVBoxLayout(Inspector)
        self.sheet.setSpacing(7)
        self.sheet.setObjectName("sheet")
        self.sheet.setContentsMargins(8, 10, 8, 12)
        self.heading = QWidget(Inspector)
        self.heading.setObjectName("heading")
        sizePolicy.setHeightForWidth(self.heading.sizePolicy().hasHeightForWidth())
        self.heading.setSizePolicy(sizePolicy)
        self.headLayout = QHBoxLayout(self.heading)
        self.headLayout.setSpacing(10)
        self.headLayout.setObjectName("headLayout")
        self.headLayout.setContentsMargins(0, 0, 0, 0)
        self.mark = QLabel(self.heading)
        self.mark.setObjectName("mark")
        sizePolicy.setHeightForWidth(self.mark.sizePolicy().hasHeightForWidth())
        self.mark.setSizePolicy(sizePolicy)
        self.mark.setMinimumSize(QSize(40, 40))
        self.mark.setMaximumSize(QSize(40, 40))
        self.mark.setTextFormat(Qt.PlainText)

        self.headLayout.addWidget(self.mark)

        self.subject = QLabel(self.heading)
        self.subject.setObjectName("subject")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.subject.sizePolicy().hasHeightForWidth())
        self.subject.setSizePolicy(sizePolicy1)
        self.subject.setTextFormat(Qt.PlainText)

        self.headLayout.addWidget(self.subject)

        self.state = QLabel(self.heading)
        self.state.setObjectName("state")
        sizePolicy.setHeightForWidth(self.state.sizePolicy().hasHeightForWidth())
        self.state.setSizePolicy(sizePolicy)
        self.state.setTextFormat(Qt.PlainText)

        self.headLayout.addWidget(self.state)

        self.folder = QToolButton(self.heading)
        self.folder.setObjectName("folder")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sizePolicy2.setHorizontalStretch(0)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.folder.sizePolicy().hasHeightForWidth())
        self.folder.setSizePolicy(sizePolicy2)
        self.folder.setIconSize(QSize(17, 17))
        self.folder.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

        self.headLayout.addWidget(self.folder)

        self.copyHash = QToolButton(self.heading)
        self.copyHash.setObjectName("copyHash")
        sizePolicy2.setHeightForWidth(self.copyHash.sizePolicy().hasHeightForWidth())
        self.copyHash.setSizePolicy(sizePolicy2)
        self.copyHash.setIconSize(QSize(17, 17))
        self.copyHash.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

        self.headLayout.addWidget(self.copyHash)

        self.extra = QToolButton(self.heading)
        self.extra.setObjectName("extra")
        sizePolicy2.setHeightForWidth(self.extra.sizePolicy().hasHeightForWidth())
        self.extra.setSizePolicy(sizePolicy2)
        self.extra.setIconSize(QSize(17, 17))
        self.extra.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)

        self.headLayout.addWidget(self.extra)

        self.headLayout.setStretch(1, 1)

        self.sheet.addWidget(self.heading)

        self.rule = QWidget(Inspector)
        self.rule.setObjectName("rule")
        sizePolicy.setHeightForWidth(self.rule.sizePolicy().hasHeightForWidth())
        self.rule.setSizePolicy(sizePolicy)
        self.rule.setMinimumSize(QSize(0, 1))
        self.rule.setMaximumSize(QSize(16777215, 1))

        self.sheet.addWidget(self.rule)

        self.body = QWidget(Inspector)
        self.body.setObjectName("body")
        sizePolicy.setHeightForWidth(self.body.sizePolicy().hasHeightForWidth())
        self.body.setSizePolicy(sizePolicy)
        self.columns = QHBoxLayout(self.body)
        self.columns.setSpacing(40)
        self.columns.setObjectName("columns")
        self.columns.setContentsMargins(0, 0, 0, 0)
        self.primaryColumn = QWidget(self.body)
        self.primaryColumn.setObjectName("primaryColumn")
        sizePolicy.setHeightForWidth(self.primaryColumn.sizePolicy().hasHeightForWidth())
        self.primaryColumn.setSizePolicy(sizePolicy)
        self.progressLayout = QVBoxLayout(self.primaryColumn)
        self.progressLayout.setSpacing(4)
        self.progressLayout.setObjectName("progressLayout")
        self.progressLayout.setContentsMargins(0, 0, 0, 0)
        self.figures = QWidget(self.primaryColumn)
        self.figures.setObjectName("figures")
        sizePolicy.setHeightForWidth(self.figures.sizePolicy().hasHeightForWidth())
        self.figures.setSizePolicy(sizePolicy)
        self.progressHeader = QHBoxLayout(self.figures)
        self.progressHeader.setSpacing(10)
        self.progressHeader.setObjectName("progressHeader")
        self.progressHeader.setContentsMargins(0, 0, 0, 0)
        self.progressTitle = QLabel(self.figures)
        self.progressTitle.setObjectName("progressTitle")
        sizePolicy1.setHeightForWidth(self.progressTitle.sizePolicy().hasHeightForWidth())
        self.progressTitle.setSizePolicy(sizePolicy1)
        self.progressTitle.setTextFormat(Qt.PlainText)

        self.progressHeader.addWidget(self.progressTitle)

        self.percent = QLabel(self.figures)
        self.percent.setObjectName("percent")
        sizePolicy.setHeightForWidth(self.percent.sizePolicy().hasHeightForWidth())
        self.percent.setSizePolicy(sizePolicy)
        self.percent.setTextFormat(Qt.PlainText)

        self.progressHeader.addWidget(self.percent)

        self.progressHeader.setStretch(0, 1)

        self.progressLayout.addWidget(self.figures)

        self.pieces = QWidget(self.primaryColumn)
        self.pieces.setObjectName("pieces")
        sizePolicy.setHeightForWidth(self.pieces.sizePolicy().hasHeightForWidth())
        self.pieces.setSizePolicy(sizePolicy)
        self.pieces.setMinimumSize(QSize(0, 8))
        self.pieces.setMaximumSize(QSize(16777215, 8))

        self.progressLayout.addWidget(self.pieces)

        self.note = QLabel(self.primaryColumn)
        self.note.setObjectName("note")
        sizePolicy1.setHeightForWidth(self.note.sizePolicy().hasHeightForWidth())
        self.note.setSizePolicy(sizePolicy1)
        self.note.setTextFormat(Qt.PlainText)

        self.progressLayout.addWidget(self.note)

        self.progressLayout.setStretch(2, 1)

        self.columns.addWidget(self.primaryColumn)

        self.stats0 = QWidget(self.body)
        self.stats0.setObjectName("stats0")
        sizePolicy.setHeightForWidth(self.stats0.sizePolicy().hasHeightForWidth())
        self.stats0.setSizePolicy(sizePolicy)
        self.grid0 = QVBoxLayout(self.stats0)
        self.grid0.setSpacing(5)
        self.grid0.setObjectName("grid0")
        self.grid0.setContentsMargins(0, 0, 0, 0)
        self.line0 = QWidget(self.stats0)
        self.line0.setObjectName("line0")
        sizePolicy.setHeightForWidth(self.line0.sizePolicy().hasHeightForWidth())
        self.line0.setSizePolicy(sizePolicy)
        self.pair0 = QHBoxLayout(self.line0)
        self.pair0.setSpacing(6)
        self.pair0.setObjectName("pair0")
        self.pair0.setContentsMargins(0, 0, 0, 0)
        self.key0 = QLabel(self.line0)
        self.key0.setObjectName("key0")
        sizePolicy1.setHeightForWidth(self.key0.sizePolicy().hasHeightForWidth())
        self.key0.setSizePolicy(sizePolicy1)
        self.key0.setTextFormat(Qt.PlainText)

        self.pair0.addWidget(self.key0)

        self.value0 = QLabel(self.line0)
        self.value0.setObjectName("value0")
        sizePolicy.setHeightForWidth(self.value0.sizePolicy().hasHeightForWidth())
        self.value0.setSizePolicy(sizePolicy)
        self.value0.setTextFormat(Qt.PlainText)

        self.pair0.addWidget(self.value0)

        self.pair0.setStretch(0, 1)

        self.grid0.addWidget(self.line0)

        self.line1 = QWidget(self.stats0)
        self.line1.setObjectName("line1")
        sizePolicy.setHeightForWidth(self.line1.sizePolicy().hasHeightForWidth())
        self.line1.setSizePolicy(sizePolicy)
        self.pair1 = QHBoxLayout(self.line1)
        self.pair1.setSpacing(6)
        self.pair1.setObjectName("pair1")
        self.pair1.setContentsMargins(0, 0, 0, 0)
        self.key1 = QLabel(self.line1)
        self.key1.setObjectName("key1")
        sizePolicy1.setHeightForWidth(self.key1.sizePolicy().hasHeightForWidth())
        self.key1.setSizePolicy(sizePolicy1)
        self.key1.setTextFormat(Qt.PlainText)

        self.pair1.addWidget(self.key1)

        self.value1 = QLabel(self.line1)
        self.value1.setObjectName("value1")
        sizePolicy.setHeightForWidth(self.value1.sizePolicy().hasHeightForWidth())
        self.value1.setSizePolicy(sizePolicy)
        self.value1.setTextFormat(Qt.PlainText)

        self.pair1.addWidget(self.value1)

        self.pair1.setStretch(0, 1)

        self.grid0.addWidget(self.line1)

        self.line2 = QWidget(self.stats0)
        self.line2.setObjectName("line2")
        sizePolicy.setHeightForWidth(self.line2.sizePolicy().hasHeightForWidth())
        self.line2.setSizePolicy(sizePolicy)
        self.pair2 = QHBoxLayout(self.line2)
        self.pair2.setSpacing(6)
        self.pair2.setObjectName("pair2")
        self.pair2.setContentsMargins(0, 0, 0, 0)
        self.key2 = QLabel(self.line2)
        self.key2.setObjectName("key2")
        sizePolicy1.setHeightForWidth(self.key2.sizePolicy().hasHeightForWidth())
        self.key2.setSizePolicy(sizePolicy1)
        self.key2.setTextFormat(Qt.PlainText)

        self.pair2.addWidget(self.key2)

        self.value2 = QLabel(self.line2)
        self.value2.setObjectName("value2")
        sizePolicy.setHeightForWidth(self.value2.sizePolicy().hasHeightForWidth())
        self.value2.setSizePolicy(sizePolicy)
        self.value2.setTextFormat(Qt.PlainText)

        self.pair2.addWidget(self.value2)

        self.pair2.setStretch(0, 1)

        self.grid0.addWidget(self.line2)

        self.grid0.setStretch(0, 1)
        self.grid0.setStretch(1, 1)
        self.grid0.setStretch(2, 1)

        self.columns.addWidget(self.stats0)

        self.stats1 = QWidget(self.body)
        self.stats1.setObjectName("stats1")
        sizePolicy.setHeightForWidth(self.stats1.sizePolicy().hasHeightForWidth())
        self.stats1.setSizePolicy(sizePolicy)
        self.grid1 = QVBoxLayout(self.stats1)
        self.grid1.setSpacing(5)
        self.grid1.setObjectName("grid1")
        self.grid1.setContentsMargins(0, 0, 0, 0)
        self.line3 = QWidget(self.stats1)
        self.line3.setObjectName("line3")
        sizePolicy.setHeightForWidth(self.line3.sizePolicy().hasHeightForWidth())
        self.line3.setSizePolicy(sizePolicy)
        self.pair3 = QHBoxLayout(self.line3)
        self.pair3.setSpacing(6)
        self.pair3.setObjectName("pair3")
        self.pair3.setContentsMargins(0, 0, 0, 0)
        self.key3 = QLabel(self.line3)
        self.key3.setObjectName("key3")
        sizePolicy1.setHeightForWidth(self.key3.sizePolicy().hasHeightForWidth())
        self.key3.setSizePolicy(sizePolicy1)
        self.key3.setTextFormat(Qt.PlainText)

        self.pair3.addWidget(self.key3)

        self.value3 = QLabel(self.line3)
        self.value3.setObjectName("value3")
        sizePolicy.setHeightForWidth(self.value3.sizePolicy().hasHeightForWidth())
        self.value3.setSizePolicy(sizePolicy)
        self.value3.setTextFormat(Qt.PlainText)

        self.pair3.addWidget(self.value3)

        self.pair3.setStretch(0, 1)

        self.grid1.addWidget(self.line3)

        self.line4 = QWidget(self.stats1)
        self.line4.setObjectName("line4")
        sizePolicy.setHeightForWidth(self.line4.sizePolicy().hasHeightForWidth())
        self.line4.setSizePolicy(sizePolicy)
        self.pair4 = QHBoxLayout(self.line4)
        self.pair4.setSpacing(6)
        self.pair4.setObjectName("pair4")
        self.pair4.setContentsMargins(0, 0, 0, 0)
        self.key4 = QLabel(self.line4)
        self.key4.setObjectName("key4")
        sizePolicy1.setHeightForWidth(self.key4.sizePolicy().hasHeightForWidth())
        self.key4.setSizePolicy(sizePolicy1)
        self.key4.setTextFormat(Qt.PlainText)

        self.pair4.addWidget(self.key4)

        self.value4 = QLabel(self.line4)
        self.value4.setObjectName("value4")
        sizePolicy.setHeightForWidth(self.value4.sizePolicy().hasHeightForWidth())
        self.value4.setSizePolicy(sizePolicy)
        self.value4.setTextFormat(Qt.PlainText)

        self.pair4.addWidget(self.value4)

        self.pair4.setStretch(0, 1)

        self.grid1.addWidget(self.line4)

        self.line5 = QWidget(self.stats1)
        self.line5.setObjectName("line5")
        sizePolicy.setHeightForWidth(self.line5.sizePolicy().hasHeightForWidth())
        self.line5.setSizePolicy(sizePolicy)
        self.pair5 = QHBoxLayout(self.line5)
        self.pair5.setSpacing(6)
        self.pair5.setObjectName("pair5")
        self.pair5.setContentsMargins(0, 0, 0, 0)
        self.key5 = QLabel(self.line5)
        self.key5.setObjectName("key5")
        sizePolicy1.setHeightForWidth(self.key5.sizePolicy().hasHeightForWidth())
        self.key5.setSizePolicy(sizePolicy1)
        self.key5.setTextFormat(Qt.PlainText)

        self.pair5.addWidget(self.key5)

        self.value5 = QLabel(self.line5)
        self.value5.setObjectName("value5")
        sizePolicy.setHeightForWidth(self.value5.sizePolicy().hasHeightForWidth())
        self.value5.setSizePolicy(sizePolicy)
        self.value5.setTextFormat(Qt.PlainText)

        self.pair5.addWidget(self.value5)

        self.pair5.setStretch(0, 1)

        self.grid1.addWidget(self.line5)

        self.grid1.setStretch(0, 1)
        self.grid1.setStretch(1, 1)
        self.grid1.setStretch(2, 1)

        self.columns.addWidget(self.stats1)

        self.columns.setStretch(0, 9)
        self.columns.setStretch(1, 5)
        self.columns.setStretch(2, 5)

        self.sheet.addWidget(self.body)

        self.sheet.setStretch(2, 1)

        self.retranslateUi(Inspector)

        QMetaObject.connectSlotsByName(Inspector)

    def retranslateUi(self, Inspector):
        Inspector.setWindowTitle(
            QCoreApplication.translate(
                "Inspector", "\u0421\u0432\u0435\u0434\u0435\u043d\u0438\u044f", None
            )
        )

        Inspector.setToolTip("")

        Inspector.setAccessibleName("")

        self.heading.setWindowTitle("")

        self.heading.setToolTip("")

        self.heading.setAccessibleName("")

        self.mark.setWindowTitle("")

        self.mark.setToolTip("")

        self.mark.setAccessibleName("")

        self.mark.setText("")
        self.subject.setWindowTitle("")

        self.subject.setToolTip("")

        self.subject.setAccessibleName("")

        self.subject.setText(
            QCoreApplication.translate(
                "Inspector",
                "\u0422\u0435\u043a\u0443\u0449\u0438\u0439 \u0441\u0435\u0430\u043d\u0441",
                None,
            )
        )
        self.state.setWindowTitle("")

        self.state.setToolTip("")

        self.state.setAccessibleName("")

        self.state.setText(QCoreApplication.translate("Inspector", "00:00:00", None))
        self.folder.setWindowTitle("")

        self.folder.setToolTip(
            QCoreApplication.translate("Inspector", "\u041f\u0430\u043f\u043a\u0430", None)
        )

        self.folder.setAccessibleName(
            QCoreApplication.translate("Inspector", "\u041f\u0430\u043f\u043a\u0430", None)
        )

        self.folder.setText(
            QCoreApplication.translate("Inspector", "\u041f\u0430\u043f\u043a\u0430", None)
        )
        self.copyHash.setWindowTitle("")

        self.copyHash.setToolTip(
            QCoreApplication.translate(
                "Inspector",
                "\u041a\u043e\u043f\u0438\u0440\u043e\u0432\u0430\u0442\u044c \u0445\u0435\u0448",
                None,
            )
        )

        self.copyHash.setAccessibleName(
            QCoreApplication.translate(
                "Inspector",
                "\u041a\u043e\u043f\u0438\u0440\u043e\u0432\u0430\u0442\u044c \u0445\u0435\u0448",
                None,
            )
        )

        self.copyHash.setText(
            QCoreApplication.translate(
                "Inspector",
                "\u041a\u043e\u043f\u0438\u0440\u043e\u0432\u0430\u0442\u044c \u0445\u0435\u0448",
                None,
            )
        )
        self.extra.setWindowTitle("")

        self.extra.setToolTip(
            QCoreApplication.translate(
                "Inspector", "\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435", None
            )
        )

        self.extra.setAccessibleName(
            QCoreApplication.translate(
                "Inspector", "\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435", None
            )
        )

        self.extra.setText(
            QCoreApplication.translate(
                "Inspector", "\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435", None
            )
        )
        self.rule.setWindowTitle("")

        self.rule.setToolTip("")

        self.rule.setAccessibleName("")

        self.body.setWindowTitle("")

        self.body.setToolTip("")

        self.body.setAccessibleName("")

        self.primaryColumn.setWindowTitle("")

        self.primaryColumn.setToolTip("")

        self.primaryColumn.setAccessibleName("")

        self.figures.setWindowTitle("")

        self.figures.setToolTip("")

        self.figures.setAccessibleName("")

        self.progressTitle.setWindowTitle("")

        self.progressTitle.setToolTip("")

        self.progressTitle.setAccessibleName("")

        self.progressTitle.setText(
            QCoreApplication.translate(
                "Inspector", "\u0413\u043e\u0442\u043e\u0432\u043e 3 \u0438\u0437 3", None
            )
        )
        self.percent.setWindowTitle("")

        self.percent.setToolTip("")

        self.percent.setAccessibleName("")

        self.percent.setText(QCoreApplication.translate("Inspector", "100 %", None))
        self.pieces.setWindowTitle("")

        self.pieces.setToolTip("")

        self.pieces.setAccessibleName("")

        self.note.setWindowTitle("")

        self.note.setToolTip("")

        self.note.setAccessibleName("")

        self.note.setText(
            QCoreApplication.translate(
                "Inspector",
                "\u041e\u0431\u0449\u0438\u0439 \u0440\u0430\u0437\u043c\u0435\u0440",
                None,
            )
        )
        self.stats0.setWindowTitle("")

        self.stats0.setToolTip("")

        self.stats0.setAccessibleName("")

        self.line0.setWindowTitle("")

        self.line0.setToolTip("")

        self.line0.setAccessibleName("")

        self.key0.setWindowTitle("")

        self.key0.setToolTip("")

        self.key0.setAccessibleName("")

        self.key0.setText(
            QCoreApplication.translate(
                "Inspector", "\u0417\u0430\u0433\u0440\u0443\u0436\u0435\u043d\u043e", None
            )
        )
        self.value0.setWindowTitle("")

        self.value0.setToolTip("")

        self.value0.setAccessibleName("")

        self.value0.setText(QCoreApplication.translate("Inspector", "0", None))
        self.line1.setWindowTitle("")

        self.line1.setToolTip("")

        self.line1.setAccessibleName("")

        self.key1.setWindowTitle("")

        self.key1.setToolTip("")

        self.key1.setAccessibleName("")

        self.key1.setText(
            QCoreApplication.translate("Inspector", "\u041e\u0442\u0434\u0430\u043d\u043e", None)
        )
        self.value1.setWindowTitle("")

        self.value1.setToolTip("")

        self.value1.setAccessibleName("")

        self.value1.setText(QCoreApplication.translate("Inspector", "0", None))
        self.line2.setWindowTitle("")

        self.line2.setToolTip("")

        self.line2.setAccessibleName("")

        self.key2.setWindowTitle("")

        self.key2.setToolTip("")

        self.key2.setAccessibleName("")

        self.key2.setText(
            QCoreApplication.translate(
                "Inspector", "\u041e\u0441\u0442\u0430\u043b\u043e\u0441\u044c", None
            )
        )
        self.value2.setWindowTitle("")

        self.value2.setToolTip("")

        self.value2.setAccessibleName("")

        self.value2.setText(QCoreApplication.translate("Inspector", "0", None))
        self.stats1.setWindowTitle("")

        self.stats1.setToolTip("")

        self.stats1.setAccessibleName("")

        self.line3.setWindowTitle("")

        self.line3.setToolTip("")

        self.line3.setAccessibleName("")

        self.key3.setWindowTitle("")

        self.key3.setToolTip("")

        self.key3.setAccessibleName("")

        self.key3.setText(QCoreApplication.translate("Inspector", "\u0421\u0438\u0434\u044b", None))
        self.value3.setWindowTitle("")

        self.value3.setToolTip("")

        self.value3.setAccessibleName("")

        self.value3.setText(QCoreApplication.translate("Inspector", "0", None))
        self.line4.setWindowTitle("")

        self.line4.setToolTip("")

        self.line4.setAccessibleName("")

        self.key4.setWindowTitle("")

        self.key4.setToolTip("")

        self.key4.setAccessibleName("")

        self.key4.setText(QCoreApplication.translate("Inspector", "\u041f\u0438\u0440\u044b", None))
        self.value4.setWindowTitle("")

        self.value4.setToolTip("")

        self.value4.setAccessibleName("")

        self.value4.setText(QCoreApplication.translate("Inspector", "0", None))
        self.line5.setWindowTitle("")

        self.line5.setToolTip("")

        self.line5.setAccessibleName("")

        self.key5.setWindowTitle("")

        self.key5.setToolTip("")

        self.key5.setAccessibleName("")

        self.key5.setText(
            QCoreApplication.translate(
                "Inspector", "\u041e\u0448\u0438\u0431\u043a\u0438 \u0445\u0435\u0448\u0430", None
            )
        )
        self.value5.setWindowTitle("")

        self.value5.setToolTip("")

        self.value5.setAccessibleName("")

        self.value5.setText(QCoreApplication.translate("Inspector", "0", None))

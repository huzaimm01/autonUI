"""Desktop GUI for autonUI, PyQt5, plain 2D top-down field view.

Click the field to set the start or add a POI, depending on the mode
buttons. The robot sprite is the top-down 2D picture made from the
uploaded CAD. Playback moves that sprite along the planned path.
Every button does what its label says. There are no placeholder buttons.
"""
import math
import os
import sys

from PyQt5 import QtCore, QtGui, QtWidgets

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import (CadError, PathPlanner, RobotConfig, generate_all, load_cad,
                 load_game, list_games, make_sprite, save_project, load_project)
from app.config import POI
from app.utils import Utils

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets", "field_backgrounds")


class FieldWidget(QtWidgets.QWidget):
    clicked = QtCore.pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(500, 320)
        self.game = None
        self.path = []
        self.pois = []
        self.start = None
        self.background = None
        self.sprite = None
        self.play_distance = 0.0
        self.playing = False
        self.robot_length = 0.9
        self.robot_width = 0.7
        self.setMouseTracking(True)

    def set_robot(self, robot):
        self.robot_length = robot.length
        self.robot_width = robot.width
        self.update()

    def set_game(self, game):
        self.game = game
        name = game.name.lower() + ".png"
        path = os.path.join(ASSETS_DIR, name)
        self.background = QtGui.QPixmap(path) if os.path.exists(path) else None
        self.path = []
        self.pois = []
        self.start = None
        self.play_distance = 0.0
        self.update()

    def set_sprite(self, pixmap):
        self.sprite = pixmap
        self.update()

    def _mapping(self):
        if not self.game:
            return 1.0, 0.0, 0.0
        w, h = self.width(), self.height()
        scale = min(w / self.game.field_length, h / self.game.field_width)
        ox = (w - self.game.field_length * scale) / 2
        oy = (h - self.game.field_width * scale) / 2
        return scale, ox, oy

    def to_screen(self, x, y):
        scale, ox, oy = self._mapping()
        return ox + x * scale, oy + (self.game.field_width - y) * scale

    def to_field(self, px, py):
        scale, ox, oy = self._mapping()
        x = (px - ox) / scale
        y = self.game.field_width - (py - oy) / scale
        return x, y

    def mousePressEvent(self, event):
        if not self.game:
            return
        x, y = self.to_field(event.x(), event.y())
        if 0 <= x <= self.game.field_length and 0 <= y <= self.game.field_width:
            self.clicked.emit(round(x, 2), round(y, 2))

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.fillRect(self.rect(), QtGui.QColor(20, 24, 30))
        if not self.game:
            painter.setPen(QtGui.QColor(200, 200, 200))
            painter.drawText(self.rect(), QtCore.Qt.AlignCenter, "Pick a game")
            return
        scale, ox, oy = self._mapping()
        fw = self.game.field_length * scale
        fh = self.game.field_width * scale
        if self.background:
            painter.drawPixmap(QtCore.QRectF(ox, oy, fw, fh), self.background,
                               QtCore.QRectF(0, 0, self.background.width(),
                                             self.background.height()))
        else:
            painter.fillRect(QtCore.QRectF(ox, oy, fw, fh), QtGui.QColor(60, 90, 60))
        # Field elements.
        for e in self.game.field_elements:
            cx, cy = self.to_screen(e.x, e.y)
            w = e.width * scale
            h = e.height * scale
            rect = QtCore.QRectF(cx - w / 2, cy - h / 2, w, h)
            if e.type == "obstacle":
                painter.fillRect(rect, QtGui.QColor(230, 120, 30, 200))
            elif e.type == "note":
                painter.setBrush(QtGui.QColor(240, 200, 40))
                painter.drawEllipse(rect)
            elif e.type == "target":
                painter.fillRect(rect, QtGui.QColor(40, 200, 90, 180))
        # Path.
        if len(self.path) > 1:
            pen = QtGui.QPen(QtGui.QColor(0, 200, 220), 3)
            painter.setPen(pen)
            pts = [QtCore.QPointF(*self.to_screen(x, y)) for x, y in self.path]
            painter.drawPolyline(QtGui.QPolygonF(pts))
        # Start marker.
        if self.start:
            cx, cy = self.to_screen(*self.start)
            painter.setBrush(QtGui.QColor(40, 220, 90))
            painter.drawEllipse(QtCore.QPointF(cx, cy), 8, 8)
        # POI markers, numbered in visit order.
        for i, poi in enumerate(self.pois):
            cx, cy = self.to_screen(poi.x, poi.y)
            color = QtGui.QColor(240, 200, 40) if poi.type == "note" else (
                QtGui.QColor(40, 200, 90) if poi.type == "target" else QtGui.QColor(120, 160, 255))
            painter.setBrush(color)
            painter.drawEllipse(QtCore.QPointF(cx, cy), 9, 9)
            painter.setPen(QtGui.QColor(0, 0, 0))
            painter.drawText(QtCore.QRectF(cx - 9, cy - 9, 18, 18),
                             QtCore.Qt.AlignCenter, str(i + 1))
            painter.setPen(QtGui.QPen(QtGui.QColor(0, 200, 220), 3))
        # Robot sprite at the playback position, or at the start.
        self._draw_robot(painter, scale)

    def _draw_robot(self, painter, scale):
        if not self.path or not self.start:
            return
        if self.playing or self.play_distance > 0:
            pos, heading = self._pose_at_distance(self.play_distance)
        else:
            pos = self.path[0]
            heading = Utils.headings(self.path)[0] if len(self.path) > 1 else 0.0
        cx, cy = self.to_screen(*pos)
        robot_w = self.robot_length * scale
        robot_h = self.robot_width * scale
        if self.sprite:
            pix = self.sprite.scaled(int(max(robot_w, 10)), int(max(robot_h, 10)),
                                     QtCore.Qt.KeepAspectRatio,
                                     QtCore.Qt.SmoothTransformation)
            transform = QtGui.QTransform()
            transform.translate(cx, cy)
            transform.rotate(-math.degrees(heading))
            transform.translate(-pix.width() / 2, -pix.height() / 2)
            painter.setTransform(transform)
            painter.drawPixmap(0, 0, pix)
            painter.resetTransform()
        else:
            painter.save()
            painter.translate(cx, cy)
            painter.rotate(-math.degrees(heading))
            painter.setBrush(QtGui.QColor(30, 120, 200))
            painter.drawRect(QtCore.QRectF(-robot_w / 2, -robot_h / 2, robot_w, robot_h))
            painter.setBrush(QtGui.QColor(255, 200, 40))
            painter.drawRect(QtCore.QRectF(robot_w / 2 - 6, -4, 6, 8))
            painter.restore()

    def _pose_at_distance(self, distance):
        total = 0.0
        for a, b in zip(self.path, self.path[1:]):
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            if total + seg >= distance:
                t = 0.0 if seg == 0 else (distance - total) / seg
                x = a[0] + (b[0] - a[0]) * t
                y = a[1] + (b[1] - a[1]) * t
                return (x, y), math.atan2(b[1] - a[1], b[0] - a[0])
            total += seg
        return self.path[-1], Utils.headings(self.path)[-1]


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("autonUI - FRC Auton Planner")
        self.resize(1100, 750)
        self.game = None
        self.robot = RobotConfig(width=0.7, length=0.9, height=0.8)
        self.start = None
        self.pois = []
        self.path = []
        self.cad_info = {}
        self.sprite_path = None
        self.mode = "poi"
        self.play_timer = QtCore.QTimer(self)
        self.play_timer.timeout.connect(self._tick_playback)

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        main_layout = QtWidgets.QHBoxLayout(central)

        side = QtWidgets.QVBoxLayout()
        main_layout.addLayout(side, 1)

        side.addWidget(QtWidgets.QLabel("Game"))
        self.game_combo = QtWidgets.QComboBox()
        self.game_combo.addItems(list_games())
        self.game_combo.currentTextChanged.connect(self._change_game)
        side.addWidget(self.game_combo)

        side.addWidget(QtWidgets.QLabel("Robot (m)"))
        robot_grid = QtWidgets.QGridLayout()
        self.width_spin = self._spin(0.1, 2.0, 0.7, 0.05)
        self.length_spin = self._spin(0.1, 2.0, 0.9, 0.05)
        self.height_spin = self._spin(0.05, 2.0, 0.8, 0.05)
        self.vel_spin = self._spin(0.5, 6.0, 3.0, 0.1)
        self.accel_spin = self._spin(0.5, 6.0, 2.0, 0.1)
        for row, (label, widget) in enumerate([
                ("Width", self.width_spin), ("Length", self.length_spin),
                ("Height", self.height_spin), ("Max vel (m/s)", self.vel_spin),
                ("Max accel (m/s2)", self.accel_spin)]):
            robot_grid.addWidget(QtWidgets.QLabel(label), row, 0)
            robot_grid.addWidget(widget, row, 1)
        side.addLayout(robot_grid)
        self.drive_combo = QtWidgets.QComboBox()
        self.drive_combo.addItems(["swerve", "differential"])
        side.addWidget(QtWidgets.QLabel("Drivetrain"))
        side.addWidget(self.drive_combo)

        self.cad_button = QtWidgets.QPushButton("Load CAD (STL, OBJ, STEP)")
        self.cad_button.clicked.connect(self._load_cad)
        side.addWidget(self.cad_button)
        self.cad_label = QtWidgets.QLabel("No CAD loaded. Robot size is manual.")
        self.cad_label.setWordWrap(True)
        side.addWidget(self.cad_label)

        side.addWidget(QtWidgets.QLabel("Click mode"))
        mode_row = QtWidgets.QHBoxLayout()
        self.start_mode_btn = QtWidgets.QPushButton("Set Start")
        self.start_mode_btn.setCheckable(True)
        self.poi_mode_btn = QtWidgets.QPushButton("Add POI")
        self.poi_mode_btn.setCheckable(True)
        self.poi_mode_btn.setChecked(True)
        self.start_mode_btn.clicked.connect(lambda: self._set_mode("start"))
        self.poi_mode_btn.clicked.connect(lambda: self._set_mode("poi"))
        mode_row.addWidget(self.start_mode_btn)
        mode_row.addWidget(self.poi_mode_btn)
        side.addLayout(mode_row)
        self.poi_type_combo = QtWidgets.QComboBox()
        self.poi_type_combo.addItems(["note", "target", "waypoint"])
        side.addWidget(QtWidgets.QLabel("POI type"))
        side.addWidget(self.poi_type_combo)

        side.addWidget(QtWidgets.QLabel("Field pieces"))
        self.piece_list = QtWidgets.QListWidget()
        self.pieces = []
        side.addWidget(self.piece_list)
        self.pin_piece_btn = QtWidgets.QPushButton("Pin Piece")
        self.pin_piece_btn.clicked.connect(self._pin_piece)
        side.addWidget(self.pin_piece_btn)

        side.addWidget(QtWidgets.QLabel("Start (m)"))
        start_row = QtWidgets.QHBoxLayout()
        self.start_x_spin = self._spin(0.0, 16.45, 1.0, 0.1)
        self.start_y_spin = self._spin(0.0, 8.10, 1.0, 0.1)
        start_row.addWidget(self.start_x_spin)
        start_row.addWidget(self.start_y_spin)
        side.addLayout(start_row)

        side.addWidget(QtWidgets.QLabel("POIs, in visit order"))
        self.poi_list = QtWidgets.QListWidget()
        side.addWidget(self.poi_list)
        poi_row = QtWidgets.QHBoxLayout()
        self.up_btn = QtWidgets.QPushButton("Move Up")
        self.down_btn = QtWidgets.QPushButton("Move Down")
        self.delete_poi_btn = QtWidgets.QPushButton("Delete POI")
        self.up_btn.clicked.connect(self._move_poi_up)
        self.down_btn.clicked.connect(self._move_poi_down)
        self.delete_poi_btn.clicked.connect(self._delete_poi)
        poi_row.addWidget(self.up_btn)
        poi_row.addWidget(self.down_btn)
        poi_row.addWidget(self.delete_poi_btn)
        side.addLayout(poi_row)

        self.plan_btn = QtWidgets.QPushButton("Plan Path")
        self.plan_btn.clicked.connect(self._plan)
        side.addWidget(self.plan_btn)
        self.play_btn = QtWidgets.QPushButton("Play")
        self.play_btn.clicked.connect(self._toggle_play)
        side.addWidget(self.play_btn)

        file_row = QtWidgets.QHBoxLayout()
        self.save_btn = QtWidgets.QPushButton("Save Project")
        self.load_btn = QtWidgets.QPushButton("Load Project")
        self.save_btn.clicked.connect(self._save_project)
        self.load_btn.clicked.connect(self._load_project)
        file_row.addWidget(self.save_btn)
        file_row.addWidget(self.load_btn)
        side.addLayout(file_row)

        export_row = QtWidgets.QHBoxLayout()
        self.java_btn = QtWidgets.QPushButton("Export Java")
        self.cpp_btn = QtWidgets.QPushButton("Export C++")
        self.pp_btn = QtWidgets.QPushButton("Export PathPlanner JSON")
        self.java_btn.clicked.connect(lambda: self._export("AutonPath.java"))
        self.cpp_btn.clicked.connect(lambda: self._export("AutonPath.cpp"))
        self.pp_btn.clicked.connect(lambda: self._export("AutonPath.path"))
        export_row.addWidget(self.java_btn)
        export_row.addWidget(self.cpp_btn)
        export_row.addWidget(self.pp_btn)
        side.addLayout(export_row)
        self.path_btn = QtWidgets.QPushButton("Export path.json and path.csv")
        self.path_btn.clicked.connect(self._export_path_files)
        side.addWidget(self.path_btn)

        self.status_label = QtWidgets.QLabel("Click the field to add a POI, or set the start first.")
        self.status_label.setWordWrap(True)
        side.addWidget(self.status_label)
        side.addStretch(1)

        self.field = FieldWidget()
        self.field.clicked.connect(self._field_clicked)
        self.field.set_robot(self.robot)
        main_layout.addWidget(self.field, 3)

        self._change_game(self.game_combo.currentText())

    def _spin(self, low, high, value, step):
        spin = QtWidgets.QDoubleSpinBox()
        spin.setRange(low, high)
        spin.setValue(value)
        spin.setSingleStep(step)
        spin.setDecimals(2)
        return spin

    def _set_mode(self, mode):
        self.mode = mode
        self.start_mode_btn.setChecked(mode == "start")
        self.poi_mode_btn.setChecked(mode == "poi")

    def _change_game(self, name):
        self.game = load_game(name)
        self.start_x_spin.setMaximum(self.game.field_length)
        self.start_y_spin.setMaximum(self.game.field_width)
        self.field.set_game(self.game)
        self.pois = []
        self.path = []
        self.start = None
        self._refresh_poi_list()
        self._refresh_piece_list()
        self.status_label.setText("%s loaded. Field %.2f m by %.2f m."
                                  % (name, self.game.field_length, self.game.field_width))

    def _refresh_piece_list(self):
        self.pieces = self.game.pinnable_pieces()
        self.piece_list.clear()
        for e in self.pieces:
            self.piece_list.addItem("%s (%s) at %.2f, %.2f"
                                    % (e.name, e.type, e.x, e.y))

    def _pin_piece(self):
        row = self.piece_list.currentRow()
        if row < 0 or row >= len(self.pieces):
            self.status_label.setText("Pick a field piece first, then press Pin Piece.")
            return
        e = self.pieces[row]
        poi = POI(e.x, e.y, e.type, e.name)
        self.pois.append(poi)
        self._refresh_poi_list()
        self.field.update()
        self.status_label.setText("Pinned %s at (%.2f, %.2f)." % (e.name, e.x, e.y))

    def _read_robot(self):
        return RobotConfig(width=self.width_spin.value(),
                           length=self.length_spin.value(),
                           height=self.height_spin.value(),
                           max_velocity=self.vel_spin.value(),
                           max_acceleration=self.accel_spin.value(),
                           drivetrain=self.drive_combo.currentText())

    def _field_clicked(self, x, y):
        if self.mode == "start":
            self.start = (x, y)
            self.start_x_spin.setValue(x)
            self.start_y_spin.setValue(y)
            self.field.start = self.start
            self.status_label.setText("Start set to (%.2f, %.2f)." % (x, y))
        else:
            snapped = self.game.snap_to_piece(x, y)
            if snapped is not None:
                poi = POI(snapped.x, snapped.y, snapped.type, snapped.name)
                self.status_label.setText("Pinned %s at (%.2f, %.2f)."
                                          % (snapped.name, snapped.x, snapped.y))
            else:
                poi_type = self.poi_type_combo.currentText()
                poi = POI(x, y, poi_type, "%s %d" % (poi_type, len(self.pois) + 1))
                self.status_label.setText("Added %s at (%.2f, %.2f)." % (poi_type, x, y))
            self.pois.append(poi)
            self.field.pois = self.pois
            self._refresh_poi_list()
        self.field.update()

    def _refresh_poi_list(self):
        self.poi_list.clear()
        for i, poi in enumerate(self.pois):
            self.poi_list.addItem("%d. %s (%s) at %.2f, %.2f"
                                  % (i + 1, poi.name, poi.type, poi.x, poi.y))
        self.field.pois = self.pois

    def _move_poi(self, delta):
        row = self.poi_list.currentRow()
        new = row + delta
        if row < 0 or new < 0 or new >= len(self.pois):
            return
        self.pois[row], self.pois[new] = self.pois[new], self.pois[row]
        self._refresh_poi_list()
        self.poi_list.setCurrentRow(new)

    def _move_poi_up(self):
        self._move_poi(-1)

    def _move_poi_down(self):
        self._move_poi(1)

    def _delete_poi(self):
        row = self.poi_list.currentRow()
        if row < 0:
            return
        del self.pois[row]
        self._refresh_poi_list()
        self.field.update()

    def _load_cad(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Load CAD", "", "CAD files (*.stl *.obj *.step *.stp)")
        if not path:
            return
        try:
            cad = load_cad(path)
        except CadError as exc:
            QtWidgets.QMessageBox.warning(self, "CAD", str(exc))
            return
        self.cad_info = {"source": cad["source"], "format": cad["format"],
                         "length": cad["length"], "width": cad["width"],
                         "height": cad["height"]}
        self.length_spin.setValue(round(cad["length"], 2))
        self.width_spin.setValue(round(cad["width"], 2))
        self.height_spin.setValue(round(cad["height"], 2))
        self.field.set_robot(self._read_robot())
        sprite_path = os.path.join(BASE_DIR, "robot_sprite.png")
        make_sprite(cad, sprite_path)
        self.sprite_path = sprite_path
        self.field.set_sprite(QtGui.QPixmap(sprite_path))
        self.cad_label.setText("CAD: %s, %.2f m long, %.2f m wide, %.2f m tall."
                               % (cad["source"], cad["length"], cad["width"], cad["height"]))
        self.status_label.setText("CAD loaded. Robot size filled from the CAD.")

    def _plan(self):
        self.robot = self._read_robot()
        self.field.set_robot(self.robot)
        self.start = (self.start_x_spin.value(), self.start_y_spin.value())
        if not self.pois:
            self.status_label.setText("Add at least one POI before planning.")
            return
        planner = PathPlanner(self.game, self.robot)
        self.path = planner.plan_path(self.start, [(p.x, p.y) for p in self.pois])
        if not self.path:
            self.status_label.setText("No valid path found. Move the start or a POI.")
            self.field.path = []
            self.field.update()
            return
        self.field.start = self.start
        self.field.path = self.path
        self.field.play_distance = 0.0
        length = planner.path_length(self.path)
        seconds = planner.estimate_time(self.path)
        self.status_label.setText("Path planned: %d points, %.2f m, about %.1f s."
                                  % (len(self.path), length, seconds))
        self.field.update()

    def _toggle_play(self):
        if not self.path:
            self.status_label.setText("Plan a path first, then press Play.")
            return
        if self.play_timer.isActive():
            self.play_timer.stop()
            self.play_btn.setText("Play")
            self.field.playing = False
        else:
            if self.field.play_distance >= Utils.path_length(self.path):
                self.field.play_distance = 0.0
            self.play_timer.start(50)
            self.play_btn.setText("Pause")
            self.field.playing = True

    def _tick_playback(self):
        planner = PathPlanner(self.game, self.robot)
        total = planner.path_length(self.path)
        seconds = max(planner.estimate_time(self.path), 0.1)
        step = total / seconds * 0.05
        self.field.play_distance += step
        if self.field.play_distance >= total:
            self.field.play_distance = total
            self.play_timer.stop()
            self.play_btn.setText("Play")
            self.field.playing = False
        self.field.update()

    def _save_project(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save Project", "auton.json", "JSON (*.json)")
        if not path:
            return
        save_project(path, self.game.name, self._read_robot(),
                     self.start or (self.start_x_spin.value(), self.start_y_spin.value()),
                     self.pois, self.path, cad_info=self.cad_info)
        self.status_label.setText("Saved to %s." % path)

    def _load_project(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Load Project", "", "JSON (*.json)")
        if not path:
            return
        try:
            data = load_project(path)
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Load", "Could not load project: %s" % exc)
            return
        self.game_combo.setCurrentText(data["game"])
        self.game = load_game(data["game"])
        robot = data["robot"]
        self.width_spin.setValue(robot.width)
        self.length_spin.setValue(robot.length)
        self.height_spin.setValue(robot.height)
        self.vel_spin.setValue(robot.max_velocity)
        self.accel_spin.setValue(robot.max_acceleration)
        self.field.set_robot(robot)
        self.start = data["start"]
        self.start_x_spin.setValue(self.start[0])
        self.start_y_spin.setValue(self.start[1])
        self.pois = data["pois"]
        self.path = data["path"]
        self.field.set_game(self.game)
        self.field.start = self.start
        self.field.path = self.path
        self._refresh_poi_list()
        self.status_label.setText("Loaded %s." % path)

    def _export(self, filename):
        if not self.path:
            self.status_label.setText("Plan a path first, then export.")
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export", filename)
        if not path:
            return
        files = generate_all(self.path, self._read_robot(), self.game.name)
        with open(path, "w") as f:
            f.write(files[filename])
        self.status_label.setText("Exported %s." % path)

    def _export_path_files(self):
        if not self.path:
            self.status_label.setText("Plan a path first, then export.")
            return
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Pick a folder")
        if not folder:
            return
        Utils.write_path_to_json(self.path, os.path.join(folder, "path.json"))
        Utils.write_path_to_csv(self.path, os.path.join(folder, "path.csv"))
        self.status_label.setText("Wrote path.json and path.csv to %s." % folder)


def launch_gui():
    app = QtWidgets.QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    launch_gui()

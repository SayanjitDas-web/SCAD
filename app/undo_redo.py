"""
Undo/Redo system using the Command Pattern.
Each undoable action is encapsulated as a Command object with redo() and undo() methods.
"""
from PySide6.QtCore import QObject, Signal
import copy


class UndoStack(QObject):
    """Manages a stack of undoable commands."""
    index_changed = Signal()  # Emitted when undo/redo state changes

    def __init__(self, parent=None):
        super().__init__(parent)
        self._commands = []
        self._index = -1  # Points to the last executed command

    def push(self, command):
        """Execute a command and push it onto the stack."""
        # Remove any commands after the current index (discard redo history)
        self._commands = self._commands[:self._index + 1]
        command.redo()
        self._commands.append(command)
        self._index += 1
        self.index_changed.emit()

    def undo(self):
        """Undo the most recent command."""
        if not self.can_undo():
            return
        command = self._commands[self._index]
        command.undo()
        self._index -= 1
        self.index_changed.emit()

    def redo(self):
        """Redo the most recently undone command."""
        if not self.can_redo():
            return
        self._index += 1
        command = self._commands[self._index]
        command.redo()
        self.index_changed.emit()

    def can_undo(self):
        return self._index >= 0

    def can_redo(self):
        return self._index < len(self._commands) - 1

    def clear(self):
        """Clear all commands."""
        self._commands.clear()
        self._index = -1
        self.index_changed.emit()

    def undo_text(self):
        if self.can_undo():
            return self._commands[self._index].description
        return ""

    def redo_text(self):
        if self.can_redo():
            return self._commands[self._index + 1].description
        return ""


# ---------------------------------------------------------------------------
# Command base
# ---------------------------------------------------------------------------

class Command:
    """Base class for all undoable commands."""
    description = "Unknown Command"

    def redo(self):
        raise NotImplementedError

    def undo(self):
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Concrete Commands
# ---------------------------------------------------------------------------

class AddShapeCommand(Command):
    """Add a shape to the project."""
    description = "Add Shape"

    def __init__(self, project, shape, render_callback):
        self.project = project
        self.shape = shape
        self.render_callback = render_callback

    def redo(self):
        self.project.shapes.append(self.shape)
        self.render_callback()

    def undo(self):
        self.project.shapes = [s for s in self.project.shapes if s.id != self.shape.id]
        self.render_callback()


class DeleteShapesCommand(Command):
    """Delete one or more shapes from the project."""
    description = "Delete"

    def __init__(self, project, shapes_with_indices, render_callback):
        """
        shapes_with_indices: list of (index, shape) tuples, sorted by index.
        """
        self.project = project
        self.shapes_with_indices = shapes_with_indices
        self.render_callback = render_callback

    def redo(self):
        ids_to_remove = {s.id for _, s in self.shapes_with_indices}
        self.project.shapes = [s for s in self.project.shapes if s.id not in ids_to_remove]
        self.render_callback()

    def undo(self):
        # Re-insert shapes at their original indices
        for idx, shape in self.shapes_with_indices:
            if idx <= len(self.project.shapes):
                self.project.shapes.insert(idx, shape)
            else:
                self.project.shapes.append(shape)
        self.render_callback()


class ModifyShapeCommand(Command):
    """Modify one or more attributes of a shape."""
    description = "Modify Property"

    def __init__(self, project, shape_id, old_values, new_values, render_callback):
        """
        old_values / new_values: dict of {attr_name: value}
        """
        self.project = project
        self.shape_id = shape_id
        self.old_values = old_values
        self.new_values = new_values
        self.render_callback = render_callback

    def _find_shape(self):
        return next((s for s in self.project.shapes if s.id == self.shape_id), None)

    def redo(self):
        shape = self._find_shape()
        if shape:
            for k, v in self.new_values.items():
                setattr(shape, k, v)
        self.render_callback()

    def undo(self):
        shape = self._find_shape()
        if shape:
            for k, v in self.old_values.items():
                setattr(shape, k, v)
        self.render_callback()


class GroupShapesCommand(Command):
    """Group multiple shapes into a Group."""
    description = "Group"

    def __init__(self, project, member_shapes, group_shape, render_callback):
        self.project = project
        self.member_shapes = member_shapes  # shapes that were at top-level
        self.member_indices = []  # will be captured on first redo
        self.group_shape = group_shape
        self.render_callback = render_callback
        self._first_run = True

    def redo(self):
        if self._first_run:
            # Capture original indices
            self.member_indices = []
            for ms in self.member_shapes:
                try:
                    idx = self.project.shapes.index(ms)
                    self.member_indices.append(idx)
                except ValueError:
                    self.member_indices.append(len(self.project.shapes))
            self._first_run = False

        # Remove member shapes from top-level
        for ms in self.member_shapes:
            if ms in self.project.shapes:
                self.project.shapes.remove(ms)
        # Add group
        self.project.shapes.append(self.group_shape)
        self.render_callback()

    def undo(self):
        # Remove group
        self.project.shapes = [s for s in self.project.shapes if s.id != self.group_shape.id]
        # Re-insert members
        for idx, ms in sorted(zip(self.member_indices, self.member_shapes)):
            if idx <= len(self.project.shapes):
                self.project.shapes.insert(idx, ms)
            else:
                self.project.shapes.append(ms)
        self.render_callback()


class UngroupShapesCommand(Command):
    """Ungroup a Group back into individual shapes."""
    description = "Ungroup"

    def __init__(self, project, group_shape, group_index, render_callback):
        self.project = project
        self.group_shape = group_shape
        self.group_index = group_index
        self.render_callback = render_callback

    def redo(self):
        # Remove group from project
        self.project.shapes = [s for s in self.project.shapes if s.id != self.group_shape.id]
        # Insert members at group's old position
        for i, member in enumerate(self.group_shape.members):
            insert_pos = min(self.group_index + i, len(self.project.shapes))
            self.project.shapes.insert(insert_pos, member)
        self.render_callback()

    def undo(self):
        # Remove the ungrouped members
        member_ids = {m.id for m in self.group_shape.members}
        self.project.shapes = [s for s in self.project.shapes if s.id not in member_ids]
        # Re-insert the group
        insert_pos = min(self.group_index, len(self.project.shapes))
        self.project.shapes.insert(insert_pos, self.group_shape)
        self.render_callback()


class MoveShapesCommand(Command):
    """Record movement of shapes by drag."""
    description = "Move"

    def __init__(self, project, shape_ids, dx, dy, render_callback):
        self.project = project
        self.shape_ids = shape_ids
        self.dx = dx
        self.dy = dy
        self.render_callback = render_callback

    def _apply_offset(self, shape, dx, dy):
        """Apply coordinate offset to a shape."""
        if hasattr(shape, 'x1'):  # Line
            shape.x1 += dx; shape.y1 += dy
            shape.x2 += dx; shape.y2 += dy
        elif hasattr(shape, 'cx'):  # Circle, Ellipse, Arc
            shape.cx += dx; shape.cy += dy
        elif hasattr(shape, 'x') and hasattr(shape, 'y'):  # Rectangle, BlockRef
            shape.x += dx; shape.y += dy
        elif hasattr(shape, 'points'):  # Polyline
            shape.points = [(px + dx, py + dy) for px, py in shape.points]
        
        # Handle groups recursively
        if hasattr(shape, 'members'):
            for member in shape.members:
                self._apply_offset(member, dx, dy)

    def redo(self):
        for sid in self.shape_ids:
            shape = next((s for s in self.project.shapes if s.id == sid), None)
            if shape:
                self._apply_offset(shape, self.dx, self.dy)
        self.render_callback()

    def undo(self):
        for sid in self.shape_ids:
            shape = next((s for s in self.project.shapes if s.id == sid), None)
            if shape:
                self._apply_offset(shape, -self.dx, -self.dy)
        self.render_callback()


class ReplaceShapesCommand(Command):
    """Replace a set of shapes with a new set of shapes (e.g. for Trim)."""
    description = "Trim"

    def __init__(self, project, old_shapes, new_shapes, render_callback):
        self.project = project
        self.old_shapes = old_shapes
        self.new_shapes = new_shapes
        self.render_callback = render_callback
        # Capture indices of old shapes to try and preserve order/layering if possible
        # For simplicity, we'll just remove old and append new, unless we want to be fancy.
        # Let's just append new ones.

    def redo(self):
        # Remove old shapes
        old_ids = {s.id for s in self.old_shapes}
        self.project.shapes = [s for s in self.project.shapes if s.id not in old_ids]
        # Add new shapes
        self.project.shapes.extend(self.new_shapes)
        self.render_callback()

    def undo(self):
        # Remove new shapes
        new_ids = {s.id for s in self.new_shapes}
        self.project.shapes = [s for s in self.project.shapes if s.id not in new_ids]
        # Add back old shapes
        self.project.shapes.extend(self.old_shapes)
        self.render_callback()

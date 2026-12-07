import unittest

from src.data_structures.queue import Queue
from src.data_structures.min_heap import MinHeap


class QueueTests(unittest.TestCase):
    def test_fifo_behavior(self):
        queue = Queue(4)
        queue.enqueue("A")
        queue.enqueue("B")
        queue.enqueue("C")

        self.assertEqual(queue.dequeue(), "A")
        self.assertEqual(queue.dequeue(), "B")
        self.assertEqual(queue.dequeue(), "C")
        self.assertTrue(queue.is_empty())

    def test_empty_and_full_behavior(self):
        queue = Queue(1)
        with self.assertRaises(IndexError):
            queue.dequeue()
        queue.enqueue(10)
        with self.assertRaises(OverflowError):
            queue.enqueue(20)


class MinHeapTests(unittest.TestCase):
    def test_extract_minimum_in_priority_order(self):
        heap = MinHeap()
        heap.insert((5, 0, "E"))
        heap.insert((1, 1, "A"))
        heap.insert((3, 2, "C"))

        self.assertEqual(heap.extract_min()[2], "A")
        self.assertEqual(heap.extract_min()[2], "C")
        self.assertEqual(heap.extract_min()[2], "E")
        self.assertTrue(heap.is_empty())

    def test_empty_heap(self):
        heap = MinHeap()
        with self.assertRaises(IndexError):
            heap.extract_min()


if __name__ == "__main__":
    unittest.main()

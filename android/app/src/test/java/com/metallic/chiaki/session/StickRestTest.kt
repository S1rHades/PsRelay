package com.metallic.chiaki.session

import org.junit.Assert.assertEquals
import org.junit.Test

class StickRestTest
{
	@Test fun offChangesNothing() = assertEquals(0.03f to -0.5f, stickRest(0.03f, -0.5f, 0))

	@Test fun aDriftingStickRests() = assertEquals(0f to 0f, stickRest(0.06f, 0.05f, 10))

	@Test fun theEdgeStaysTheEdge()
	{
		assertEquals(1f, stickRest(1f, 0f, 20).first, 1e-6f)
		assertEquals(0.5f, stickRest(0.6f, 0f, 20).first, 1e-6f)
	}
}
